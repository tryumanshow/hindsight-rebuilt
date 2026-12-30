# Third-party notices

The rest of this repository is under the MIT licence in [LICENSE](LICENSE). The parts below come from others.

## The authors' code of the paper

From https://github.com/vectorize-io/hindsight, the code of the paper's authors:

- the prompts in `src/hindsight_memory/official/prompting/` and the settings in `src/hindsight_memory/official/`, which follow
  what that code does where it differs from the paper
- the LoCoMo judge prompt in `src/hindsight_memory/evaluation/judge_prompts.py`
- some default values that the paper leaves open, in `src/hindsight_memory/core/config.py`,
  `src/hindsight_memory/adapters/local_models.py` and `src/hindsight_memory/timeline/periods.py`. Each says so in a comment

They are used under this licence:

```
MIT License

Copyright (c) 2025 Vectorize AI, Inc.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
