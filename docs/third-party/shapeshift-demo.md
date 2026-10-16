# ShapeShift demo attribution

The ACRE comparison demo is inspired by the interaction and architecture of
[anishfn/shapeshift](https://github.com/anishfn/shapeshift), inspected at
commit `5e24166dcbde6e794f0bd5b1b4bd395aaee5fc19`.

ShapeShift's central pattern is preserved conceptually: a model selects a typed
card while deterministic code performs calculations and parsing. The ACRE demo
uses an independently implemented Python parser and independently implemented
HTML interface; it does not vendor the upstream Next.js application.

The upstream project is distributed under the MIT License:

> MIT License
>
> Copyright (c) 2026 Shapeshift contributors
>
> Permission is hereby granted, free of charge, to any person obtaining a copy
> of this software and associated documentation files (the "Software"), to deal
> in the Software without restriction, including without limitation the rights
> to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
> copies of the Software, and to permit persons to whom the Software is
> furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all
> copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
> IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
> FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
> AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
> LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
> OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
> SOFTWARE.

