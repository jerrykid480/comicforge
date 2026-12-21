# Real archive regression samples

ComicSmith's real-world reference pair was supplied during development on 2026-12-20:

| Reference | Format | Archive type | Expected image pages | Embedded metadata |
|---|---|---|---:|---|
| Teenage Mutant Ninja Turtles (TMNT) #023 (2026) | CBZ | ZIP | 29 | ComicInfo.xml |
| Teenage Mutant Ninja Turtles (TMNT) #024 (2026) | CBR | RAR5 | 31 | ComicInfo.xml |

The original comic archives are copyrighted user-provided material. They are intentionally
not committed to GitHub. Keep local copies in `test-data/real-comics/`, which is ignored
by Git, and set the fixture environment variables described below.

## Run the real-sample tests

From the repository root, install backend development dependencies and make sure 7-Zip
with its RAR support plugin is available on the host. On Debian-based systems, the packages
are `7zip` and `7zip-rar`. The Docker image installs these packages as part of its runtime.

```bash
cd backend
COMICSMITH_CBZ_FIXTURE="../test-data/real-comics/Teenage Mutant Ninja Turtles (TMNT) #023 (2026).cbz" \
COMICSMITH_RAR5_FIXTURE="../test-data/real-comics/Teenage Mutant Ninja Turtles (TMNT) #024 (2026).cbr" \
pytest -q tests/test_real_archive_fixtures.py
```

To verify the actual Docker application path, start the stack and upload the local RAR5 sample
to the running API:

```bash
docker compose up -d --build
curl -f -X POST \
  -F "file=@test-data/real-comics/Teenage Mutant Ninja Turtles (TMNT) #024 (2026).cbr" \
  http://localhost:8000/api/comics/inspect
```

The API response should report `archive_type: cbr`, `page_count: 31`, and populated
ComicInfo metadata. This exercises the deployed container's `rarfile` and 7-Zip RAR backend
rather than the mocked RAR reader.

These tests are optional in ordinary CI because the copyrighted archives are not present
there. The synthetic archive tests remain the always-on CI regression coverage.

The expected page counts are tied to these two reference samples. If the samples are
replaced with different editions, update the expectations deliberately rather than silently
weakening the regression test.
