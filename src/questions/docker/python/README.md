# Questions Python Sandbox Image

The runtime image used by the Docker execution backend is:

```text
questions-python:3.15.2
```

## Build on Windows (PowerShell)

From the repository root:

```powershell
.\scripts\build-questions-image.ps1
```

The script checks for `python:3.15.2-slim-bookworm` locally and downloads it only when it is missing. The custom image build then uses `--pull=false` and `--network=none`. The Dockerfile intentionally contains no `apt`, `pip`, or other network-dependent installation steps.

## Transfer the image to another Docker host

On the source host:

```powershell
docker save --output questions-python-3.15.2.tar questions-python:3.15.2
```

On the destination host:

```powershell
docker load --input questions-python-3.15.2.tar
```

The saved image archive includes the layers needed by the target image. Runtime submissions use `--pull=never` and containers use `--network=none`; therefore, neither submission execution nor test execution needs registry or internet access.

## Production configuration

Set:

```env
DEBUG=False
QUESTIONS_EXECUTION_BACKEND=docker
QUESTIONS_PYTHON_IMAGE=questions-python:3.15.2
```

The `local` execution backend is intentionally restricted to Django development mode because it runs submitted code with the host user's permissions and is not a security sandbox.
