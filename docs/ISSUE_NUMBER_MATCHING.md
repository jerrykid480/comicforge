# Issue-number matching

## Approved behavior

Issue-number matching canonicalizes equivalent decimal and fractional forms before comparing local filenames, ComicInfo values, and ComicVine issue records.

Examples:
- `1.50`, `1.5`, and `1.5000` match.
- `½`, `1/2`, and `0.5` match.
- `1½` and `1 1/2` match `1.5`.
- `¼` and `1/4` match `0.25`.
- `¾` and `3/4` match `0.75`.

The shared normalizer is the only canonicalization path. Filename parsing recognizes fraction notation and preserves the original issue text in its parsed result. Candidate matching compares canonical values.

## Boundaries

- Do not change negative issue-number semantics: `-1` remains distinct from `1`.
- Do not change compound issue-number semantics such as `100-2`.
- Preserve nonnumeric labels and suffix matching.
- Fractions with non-terminating decimal expansions are not converted to an approximate decimal key.
- For ComicVine volume searches, decimal and fractional notation is not sent as an issue-number provider filter. The search retains its volume and year filters, then applies canonical exact matching locally. Integer searches retain the provider issue-number filter.
- Integer ComicVine issue searches retain their existing provider filter.

## Regression coverage

Tests cover decimal trailing-zero equivalence, common vulgar and slash fractions, mixed fractions, negative fraction signs, filename extraction, suffix preservation, and unchanged negative/compound identifiers.
