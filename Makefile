.PHONY: test-browser film witness portraits web-data web-check test-sdk test-starter surface surface-check install format format-check lint typecheck test build check clean

UV ?= uv

install:
	$(UV) sync

format:
	$(UV) run ruff format src tests scripts

format-check:
	$(UV) run ruff format --check src tests scripts

lint:
	$(UV) run ruff check src tests scripts

typecheck:
	$(UV) run mypy

test:
	$(UV) run pytest

# Compare the checker with the real SDK. Installs bittensor in a throwaway environment.
SDK_RUN = UV_PROJECT_ENVIRONMENT=.venv-sdk $(UV) run --group sdk
SDK_ARGS = --v10 .cache/bittensor-v10 --out src/subnetready/data/sdk-surface.json

test-sdk:
	$(SDK_RUN) pytest tests/sdk -o norecursedirs= -W default

# Use the built page in a real browser, under the headers it is published with.
test-browser:
	npm --prefix web run build
	$(UV) run --with playwright --with pytest-xdist pytest tests/browser -o norecursedirs= -W default -n 4

# Generate a subnet, run its own tests, and (LOCALNET=1) run it on a local chain.
test-starter:
	rm -rf .cache/starter-subnet
	$(UV) run subnetready init .cache/starter-subnet
	cd .cache/starter-subnet && $(UV) run pytest -q
	$(if $(LOCALNET),cd .cache/starter-subnet && $(UV) run python scripts/localnet.py)

# Register the forgers as miners on a local chain and see who it pays. Takes about 90 seconds,
# most of it the chain's own wait between two weight sets. Start the chain first.
witness: test-starter
	cd .cache/starter-subnet && PYTHONPATH=../../src:scripts $(UV) run python ../../scripts/witness.py $(abspath $(OUT))

# Rebuild the recorded SDK surface and the parsed migration guide.
.cache/bittensor-v10:
	$(UV) pip install --quiet --no-deps --target $@ bittensor==10.5.0

surface: .cache/bittensor-v10
	$(SDK_RUN) python scripts/build_surface.py $(SDK_ARGS)
	$(UV) run python scripts/build_guide.py --out src/subnetready/data/guide.json

# Sculpt and light the crew's heads again.
portraits:
	$(UV) run python scripts/portraits.py

# Bundle the engine and example results for the web playground.
web-data:
	$(UV) run python scripts/build_web.py

web-check:
	$(UV) run python scripts/build_web.py --check

# Shoot web/public/demo.mp4 and og-card.png. Needs ffmpeg and Playwright's Chromium.
film:
	npm --prefix web run build
	$(UV) run --with playwright --with numpy --with pyte python scripts/film.py $(SCENES)

surface-check: .cache/bittensor-v10
	$(SDK_RUN) python scripts/build_surface.py $(SDK_ARGS) --check
	$(UV) run python scripts/build_guide.py --out src/subnetready/data/guide.json --check

build:
	$(UV) build

check: format-check lint typecheck test web-check build

clean:
	rm -rf dist build .pytest_cache .mypy_cache .ruff_cache .coverage htmlcov
	find src tests -type d -name __pycache__ -prune -exec rm -rf {} +
