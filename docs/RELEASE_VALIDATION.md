# Alpha 1 release validation

Built version `2.0.0a1` from a clean source snapshot using the committed-format uv lock. Build targets separate the packaged app from historical and research materials. The wheel contains the three CLI entry points and the local HTML, CSS and JavaScript assets. The source distribution also contains repository documentation, tests, benchmark scripts and historical source. Model weights, user libraries, generated MIDI, third-party datasets and test environments are outside both distributions.

| Check | Observed result |
| --- | --- |
| Python tests | 24 passed on Linux x86-64 with CPython 3.12.15 and 3.14.10. |
| Offline package smoke | Installed the wheel into a new 3.12.15 environment and the sdist into a new 3.14.10 environment, using cached packages. The same seed and prompt exported byte-identical MIDI and manifests. |
| Installed Studio | Chromium generated a batch, played a muted preview with a moving playhead, cast a vote, reloaded the ranked batch and downloaded MIDI. Tested narrow portrait layout. |
| Artifact inspection | Wheel and sdist expose the expected license and entry points. The release files have SHA-256 checksums. |
| GitHub Actions | Read-only CI definition covers Python 3.12 and 3.14, Ruff, pytest and wheel installation. The local command equivalents passed. A hosted workflow run requires the workflow to reach GitHub. |

## Runtime dependency notices

| Project | Tested version | Declared licensing |
| --- | --- | --- |
| MelodAI | 2.0.0a1 | [MIT](../LICENSE). |
| Mido | 1.3.3 | MIT, verified against installed metadata and its license file. [Source](https://github.com/mido/mido). |
| packaging | 26.4 | Apache-2.0 or BSD-2-Clause, verified against installed metadata and both bundled notices. [Package](https://pypi.org/project/packaging/26.4/). |

The wheel depends on Mido and its packaging dependency through normal installation. It does not vendor their code. Browser synthesis uses Web Audio and local code. Development and research groups do not ship as app runtime dependencies. See the [model and dataset review](LICENSING_REVIEW.md) for separate research artifacts.

## Review status

The alpha is suitable for preview feedback. Human evidence for music quality and personalization is pending. Public release requires the owner's approval, a passing hosted checks run on the release commit and publication of the release artifacts attached to that commit.
