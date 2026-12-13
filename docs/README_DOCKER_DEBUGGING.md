# Inspecting Docker builds

Notes for looking inside LROSE builds that run in Docker containers:
listing and entering containers, and getting at the logs when a build
fails.

## Listing containers

```
docker ps          # running containers
docker ps -a       # all containers, including stopped ones
```

The output shows each container's ID, image, command, status and name.
Refer to a container by its name, or by the first few characters of
its ID.

## Connecting to a running container

`docker exec` starts a new shell inside a running container. Exiting
that shell leaves the container running.

```
docker exec -it <name-or-id> bash        # or sh, if the image has no bash
```

Other useful commands:

```
docker exec <name> ps aux                # run one command, no shell
docker logs -f <name>                    # follow the container's output
docker cp <name>:/tmp/build-logs ./logs  # copy files out
docker attach <name>                     # connect to the main process
```

Avoid `docker attach` unless you need it. It connects your terminal to
the container's main process, so Ctrl-C stops the container. To leave
without stopping it, press Ctrl-P then Ctrl-Q.

## `docker build` versus `docker run`

The release scripts (`docker/*/do_lrose_build.*`) build an image from a
generated Dockerfile with `docker build`. Recent Docker versions build
with BuildKit, and BuildKit build steps:

- do not appear in `docker ps`, so you cannot `exec` into a build while
  it runs;
- are discarded when a `RUN` step fails. The logs written inside the
  step (e.g. `/tmp/build-logs`) go with it, and no container is left to
  inspect.

Watch a `docker build` with `--progress=plain`, which prints the full
output instead of a collapsed view. After a successful build, start a
container from the finished image to look around:

```
docker run -it --rm build.lrose-core/rockylinux:9 bash
```

A build started with `docker run` is an ordinary container, so
`docker ps`, `docker exec` and `docker logs` all work while it runs, and
the container is still there after it ends. Use `docker run` for test
and debugging builds; `docker/run_branch_build_test` does this.

## Getting at the logs when a build fails

### Builds started with `docker run`

1. **Mount the log directory from the host.** The logs appear on the
   host while the build runs, and stay there whatever happens to the
   container:

   ```
   docker run --name lrose-test-rocky9 \
     -v $HOME/docker-test/rocky9/logs:/tmp/build-logs \
     custom/rockylinux:9 bash -c 'cd ~/git/lrose-bootstrap/scripts && \
       ./do_build_all_cmake.py ... --logDir /tmp/build-logs'
   ```

   Follow progress with `tail -f` on the host.

   Files written through a mount by a container running as root are
   owned by root on the host. Change their owner before the container
   exits (`run_branch_build_test` does this), or you will need `sudo`
   to delete them.

2. **Keep the container running if the build fails**, so you can enter
   it, look at the build tree, rerun `make` in one directory, and so on:

   ```
   bash -c './do_build_all_cmake.py ... || { echo BUILD FAILED; sleep infinity; }'
   ```

   Then `docker exec -it lrose-test-rocky9 bash`. Remove it when done
   with `docker rm -f lrose-test-rocky9`.

3. **If the container has already exited.** Without `--rm`, a stopped
   container stays until it is removed:

   ```
   docker ps -a                                   # find it (Exited)
   docker cp lrose-test-rocky9:/tmp/build-logs .  # copy files out
   docker commit lrose-test-rocky9 lrose-debug    # snapshot it as an image
   docker run -it --rm lrose-debug bash           # and start a shell in it
   ```

   `docker exec` does not work on a stopped container, and
   `docker start` would rerun the build command, so snapshot it with
   `docker commit` instead.

### Builds started with `docker build` (the release scripts)

Harder, because a failed step leaves nothing behind. Roughly from best
to worst:

- End the build step with `|| touch /tmp/BUILD_FAILED`, so the image is
  still created, then `docker run -it` the image and inspect it. The
  release script must then check for the marker file, so that a failed
  build is not treated as a success.
- `docker buildx debug` opens a shell at the failing step. It is
  experimental, and its syntax has changed between versions, so do not
  rely on it in scripts.
- The older builder, `DOCKER_BUILDKIT=0 docker build ...`, keeps the
  failed step's container, which shows in `docker ps -a` and can be
  snapshotted with `docker commit`. That builder is deprecated.

Possible later change: switch the release builds to `docker run` with a
mounted log directory, so failed release builds also leave their logs
on the host.
