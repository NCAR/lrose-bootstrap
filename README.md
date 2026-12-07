# lrose-bootstrap

The lrose-bootstrap repository contains:

* scripts for checking out and building LROSE.
* docker scripts for creating .rpm and .deb package files. 

This is a small repository that is quick to check out.

## Checkout and build lrose-core using cmake

In ```scripts```, run:

```
  ./do_build_all_cmake.py
```

to clone lrose-core from github, build it using ```cmake``` in a temporary location, install it, and check the install. ```do_build_all_cmake.py``` calls ```lrose_checkout_and_build_cmake.py``` for lrose-core, and can then build fractl, vortrac and samurai (```--fractl```, ```--vortrac```, ```--samurai```).

```--package``` selects the lrose-core cmake preset: ```lrose-core``` (the default, the full core) or ```samurai``` (only the libraries samurai needs). ```--tag``` builds a tag or branch of lrose-core.

Run:

```
  ./do_build_all_cmake.py --help
```

for the usage. On LINUX, first install the required packages with ```install_linux_packages.py```.

These scripts need cmake 3.21 or later, and a version of lrose-core with ```CMakePresets.json```. For older lrose-core releases, use lrose-bootstrap at tag ```pre-cmake-only```.

See also: [Build LROSE automatically using cmake](https://github.com/NCAR/lrose-core/blob/master/docs/build/LROSE_cmake_build.auto.md)

## Create a source release

See: [Creating an LROSE release](./docs/README_CREATE_RELEASE.md)

## Create packages using Docker

See: [Creating packages](./docker/README.md)

## Build CIDD and push image to DockerHub

See: [Build CIDD for docker](./docker/docs/create_cidd_image_and_push_to_dockerhub.md)

## Build solo3 and push image to DockerHub

See: [Build solo3 for docker](./docker/docs/create_solo3_image_and_push_to_dockerhub.md)

