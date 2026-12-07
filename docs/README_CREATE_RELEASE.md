# Creating an LROSE release

An LROSE release consists of:

* a source tar file, attached to the GitHub release
* a Homebrew formula, for homebrew-lrose
* .rpm and .deb packages, built with Docker
* (optionally) a conda package

Binary tar files are no longer produced.

## 1. Tag lrose-core

In GitHub, at:

```
  https://github.com/ncar/lrose-core
```

create a tag for lrose-core, e.g. `lrose-core-20260101`.

## 2. Create the source release

The source release is made by
[scripts/create_core_src_release.py](../scripts/create_core_src_release.py).
It clones lrose-core at the tag, and creates the tar file with
`git archive`, so the tar file holds exactly the tracked files, less
those marked `export-ignore` in lrose-core's `.gitattributes`
(`deprecated/` and the legacy `Makefile.legacy` files). Added to it are:

* `ReleaseInfo.txt` (package, version, release name)
* `share/color_scales`, from lrose-displays
* `lrose-netcdf/`, the scripts for building netCDF and HDF5 from source

The release builds with plain cmake. See
[LROSE_build_src_release.md](https://github.com/NCAR/lrose-core/blob/master/docs/build/LROSE_build_src_release.md).

The usage is:

```
Usage: create_core_src_release.py [options]

Options:
  -h, --help            show this help message and exit
  --debug               Set debugging on
  --verbose             Set verbose debugging on
  --osx                 Configure for MAC OSX
  --package=PACKAGE     Package name. Only lrose-core (default) is supported.
  --releaseDir=RELEASETOPDIR
                        Top-level release dir, default: ~/releases
  --tag=TAG             Tag for cloning from git, default master
  --logDir=LOGDIR       Log dir, default: /tmp/logs/create_core_src_release
  --force               force, do not request user to check it is OK to
                        proceed
```

Run:

```
  cd lrose-bootstrap/scripts
  ./create_core_src_release.py --tag lrose-core-20260101
```

The release is saved in `~/releases/lrose-core`:

```
  lrose-core-yyyymmdd.src.tgz
  lrose-core.rb
  ReleaseInfo.txt
```

`lrose-core.rb` is the Homebrew formula for this tar file, with its
sha256 checksum. Previous releases are moved to
`~/releases/lrose-core/previous_releases`.

`--osx` gives the tar file the name `lrose-core-yyyymmdd.src.mac_osx.tgz`
and saves it in `~/releases/lrose-core/osx`. The contents are the same
as without `--osx`.

## 3. Upload to the GitHub release

Create a GitHub release for the tag, and upload:

```
  ~/releases/lrose-core/lrose-core-yyyymmdd.src.tgz
```

The URL in `lrose-core.rb` points to this upload, so the release name
on GitHub must match the tag.

## 4. Homebrew

Copy `lrose-core.rb` into the homebrew-lrose repository
(`Formula/lrose-core.rb`), and test it with `brew install`.

## 5. Packages

Build the .rpm and .deb packages with Docker. See
[Creating packages](../docker/README.md).

## Checking a build before a release

To build and check lrose-core from the tag, outside Docker:

```
  cd lrose-bootstrap/scripts
  ./do_build_all_cmake.py --tag lrose-core-20260101
```

This builds with the `default` preset and checks the install against
`checklists/apps_check_list.lrose-core` and
`checklists/libs_check_list.lrose-core`.
