"""Refreshes observations without holding up a retain (§4.1.6)."""

import logging
from threading import TIMEOUT_MAX, Condition, Thread

from hindsight_memory.core.checks import checked
from hindsight_memory.core.errors import (
    BankNotFoundError,
    InvalidArgumentError,
    ModelResponseError,
    ModelUnavailableError,
    StoreError,
)
from hindsight_memory.store.contract import StaleEntity
from hindsight_memory.tempr.observations import ObservationWriter

__all__ = ["ObservationRefresher"]


logger = logging.getLogger(__name__)


@checked
class ObservationRefresher:
    """One worker thread. What is left to do lives in the store, so the thread only remembers which banks to visit."""

    def __init__(self, writer: ObservationWriter) -> None:
        """Start the worker on first use.

        Args:
            writer: Does the refreshing.

        """
        self._writer = writer
        self._changed = Condition()
        self._waiting: dict[str, bool] = {}  # whether to retry what failed before
        self._failed: dict[str, list[StaleEntity]] = {}
        self._current: str | None = None
        self._is_closed = False
        self._worker: Thread | None = None

    def request_refresh(self, bank_id: str, should_retry: bool = True) -> None:
        """Ask for a bank's stale entities to be refreshed. A bank that is already waiting is not added twice.

        Args:
            bank_id: The bank.
            should_retry: Whether to ask the model again about entities that it failed on before.

        """
        with self._changed:
            if self._is_closed:
                return
            self._waiting[bank_id] = should_retry or self._waiting.get(bank_id, False)
            if self._worker is None:
                self._worker = Thread(target=self._work, name="observations", daemon=True)
                self._worker.start()
            self._changed.notify_all()

    def wait_until_idle(self, timeout_s: float, bank_id: str | None = None) -> bool:
        """Wait for the requested banks.

        Args:
            timeout_s: The longest wait.
            bank_id: Wait only for this bank.

        Returns:
            Whether everything was refreshed in time.

        Raises:
            InvalidArgumentError: The wait is negative, or longer than a thread can wait.

        """
        if not 0 <= timeout_s <= TIMEOUT_MAX:
            raise InvalidArgumentError(f"timeout_s must be from 0 to {TIMEOUT_MAX:.0f}, not {timeout_s}")
        with self._changed:
            is_idle = self._changed.wait_for(lambda: not self._has_work(bank_id), timeout_s)
            has_failed = bool(self._failed) if bank_id is None else bank_id in self._failed
            return is_idle and not has_failed

    def close(self) -> None:
        """Finish the entity at hand, give back what failed, and stop.

        This process will not retry them. Without the release, the next one would find nothing to do and call the
        bank up to date until the leases ended.
        """
        with self._changed:
            self._is_closed = True
            self._waiting.clear()
            self._changed.notify_all()
        if self._worker is not None:
            self._worker.join()
        for bank_id, failed in self._failed.items():
            self._release(bank_id, failed)
        self._failed.clear()

    def _release(self, bank_id: str, failed: list[StaleEntity]) -> None:
        """End the leases of entities that could not be refreshed. If that fails too, they end by themselves."""
        try:
            for claimed in failed:
                self._writer.release(bank_id, claimed)
        except BankNotFoundError:
            pass  # it was deleted meanwhile, and the leases with it
        except StoreError:
            logger.exception("the leases of bank %s were not ended early", bank_id)

    def _has_work(self, bank_id: str | None) -> bool:
        """Tell whether a bank, or any bank, is waiting or being refreshed. The caller holds the lock."""
        if bank_id is None:
            return bool(self._waiting) or self._current is not None
        return bank_id in self._waiting or self._current == bank_id

    def _work(self) -> None:
        """Take one bank after the other until closed."""
        while True:
            with self._changed:
                self._current = None
                self._changed.notify_all()
                self._changed.wait_for(lambda: self._waiting or self._is_closed)
                if self._is_closed:
                    return
                bank_id = next(iter(self._waiting))
                should_retry = self._waiting.pop(bank_id)
                self._current = bank_id
                before = self._failed.pop(bank_id, [])
            failed = self._refresh_bank(bank_id, before, should_retry)
            if failed:
                with self._changed:
                    self._failed[bank_id] = failed

    def _refresh_bank(self, bank_id: str, owed: list[StaleEntity], should_retry: bool) -> list[StaleEntity]:
        """Refresh a bank's stale entities, last those that failed before: their claims are still held here.

        What fails is logged and stays stale in the store. Returns what is still owed.
        """
        failed: list[StaleEntity] = []
        while not self._is_closed:
            claimed = None
            try:
                claimed = self._writer.claim_next(bank_id)
                if claimed is not None:  # it was mentioned again, and the new claim covers the old one
                    owed = [each for each in owed if each.entity.entity_id != claimed.entity.entity_id]
                elif owed and should_retry:
                    claimed = owed.pop(0)
                else:
                    break
                self._writer.refresh_entity(bank_id, claimed.entity, claimed)
            except BankNotFoundError:
                return []  # it was deleted meanwhile, so nothing is left to do
            except ModelResponseError as error:
                logger.exception("no observations for one entity of bank %s", bank_id)
                failed += filter(None, [claimed])
                if isinstance(error, ModelUnavailableError):  # the other entities would fail too
                    return failed + owed
            except Exception:  # the thread must outlive any one bank
                logger.exception("refreshing the observations of bank %s stopped", bank_id)
                return [*failed, *filter(None, [claimed]), *owed]
        return failed + owed
