# Fastest Run-Length Encoder

[![Bounty](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58.svg)](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)
[![Rank](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/Oksidasi13/run-length-encoder-01/rank.svg)](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)
[![Reward](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/Oksidasi13/run-length-encoder-01/reward.svg)](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)

Encodes one line of lowercase letters by run length (`aaabbc` -> `a3b2c1`),
as fast as possible in Python 3.13, standard library only. Reads the single
file in `$MAKEFUN_INPUT_DIR` (default `/input`) and writes the encoding to
the matching `.out` file in `$MAKEFUN_OUTPUT_DIR` (default `/output`).

## Approach

No per-letter Python loop and no `re` import. The line is treated as one
big integer, one byte lane per letter (SWAR):

- `x ^ (x >> 8)` marks run starts (nonzero lanes), expanded to a `0xFF`
  mask with one `bytes.translate`. If no diff lane after the first is
  zero (`diff.find(0, 1)`), every run has length 1 and the answer is a
  pure interleave with `1`; a single run for the whole line is caught by
  sampled zero diff lanes gating an exact repeat comparison.
- Trailing run lengths for all positions at once, by doubling:
  `c += (c >> 8k) & m` for `k = 1, 2, 4, 8`, where `m` marks lanes whose
  run is longer than `k`. Lane sums stay <= 16, so integer addition never
  carries between lanes. Counts cap at 16 however long the longest run
  is, so the doubling never needs the `k = 16, 32, 64` steps.
- Letter-at-run-start bytes and count-at-run-end bytes (digit character
  for counts 1-9, a marker byte for 10-15, `0xFF` for >= 16) are
  interleaved into a `bytearray` by stride assignment, then a single
  `translate` deletes the zero slots, leaving `letter count letter count`.
- Marker bytes are replaced by their decimal counts; runs of at least 16
  get their exact length from the run-start mask and are spliced in with
  one `split`/`join`.

## Local benchmark

Simulated hidden-test shapes (single letter, one 900k run, alternating
letters, alphabet repeats, random 2/26-letter lines, ~190k short runs
with long runs up to 100k, digit-boundary run lengths, 704,791 letters
over `abc`, halving run lengths), in-process CPU time, best of 15 per
shape, summed over the 10 shapes: this entry ~72 ms, the previous
cap-at-128 version ~82 ms. Outputs byte-identical between the two and
against a naive encoder: every string over `abc` up to length 9 and
over `ab` up to length 12, run lengths around
8/9/10/15/16/17/99/100/127/128/255/100000/900000 alone and embedded,
400 random mixed inputs, the public examples, and fresh-process runs
twice each with LF, CR LF, CR and no line ending.
