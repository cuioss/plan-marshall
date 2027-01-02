#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Shared AsciiDoc image-macro grammar.

The block form (``image::target[attrs]``) and the inline form
(``image:target[attrs]``) differ only in the second colon, so one pattern reads
both and its ``separator`` group names which one matched. ``_cmd_stats`` counts
block images with it and ``_cmd_verify_links`` resolves the targets, so the
grammar is stated once rather than copied into each command module.
"""

import re

#: The AsciiDoc block and inline image macros. ``(?<!\\)`` keeps an escaped
#: ``\image::`` from matching, and the target may carry no whitespace or ``[``.
#: ``separator`` is ``::`` for the block form and ``:`` for the inline form.
IMAGE_MACRO_RE = re.compile(r'(?<!\\)\bimage(?P<separator>::|:)(?P<target>[^\s\[]+)\[(?P<attrs>[^\]]*)\]')
