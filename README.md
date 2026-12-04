# laminprofiler: Track benchmarking, profiling, and other software quality metrics

Runs are written to `laminlabs/lamindb-dev` on a local run and on a GitHub `push`. Pull requests still enforce `--threshold` and do not write.

## Track benchmarks

Benchmarking is based on the `pytest-benchmark` plugin. You write a pytest function for every task and run them this way:

```bash
laminprofiler benchmark profiling
laminprofiler benchmark profiling/my_script.py
```

Any such run will create a benchmarking artifact where each measurement is for a benchmarking task:

<img width="800" src="https://lamin-site-assets.s3.amazonaws.com/.lamindb/Vw4VIoZldeDMXXP80000.png" >

Profiling information is part of the run report and is collected after benchmarks ran:

<img width="800" src="https://lamin-site-assets.s3.amazonaws.com/.lamindb/GB2biXFqvr04VYDT0000.png" >

## Track coverage

You can calculate coverage and save the `coverage.xml` artifact this way:

```bash
laminprofiler coverage coverage.xml
```

## Track git commits and products

All artifacts and high-level metrics are joined on tracked git commits:

<img width="800" src="https://lamin-site-assets.s3.amazonaws.com/.lamindb/W2jE4ucJXTCB6xXe0000.png" >

## Usage in CI

Example: https://github.com/laminlabs/lamin-cli/blob/main/.github/workflows/build.yml
