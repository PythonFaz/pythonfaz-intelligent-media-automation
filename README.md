# PythonFaz Intelligent Media Automation

![Project banner](assets/banner.png)

![Python](https://img.shields.io/badge/Python-3.12-3776AB)
![AI](https://img.shields.io/badge/Applied%20AI-Engineering-3776AB)
![Tests](https://img.shields.io/badge/Tests-18%2F18%20Passed-brightgreen)
![Version](https://img.shields.io/badge/Version-2.1-blue)
![License](https://img.shields.io/badge/License-MIT-green)
![Status](https://img.shields.io/badge/Status-Partially%20Validated-orange)

## Project Overview

PythonFaz Intelligent Media Automation is a Python-based audiovisual production and intelligent automation platform that integrates generative AI, speech recognition, text-to-speech, video processing, content publishing and analytics.

The project demonstrates the practical application of artificial intelligence and software engineering to automate complex, multi-stage digital content workflows.

Developed as part of the PythonFaz Applied AI Engineering portfolio.

## Key Features

- AI-assisted content analysis and processing.
- Automatic speech recognition and transcription.
- AI-powered voice generation.
- Automated subtitle generation.
- Video clipping, editing and compression.
- Vertical video conversion for short-form content.
- AI-assisted thumbnail generation.
- Automated audiovisual production workflows.
- YouTube publishing and channel analytics.
- Automated spreadsheet, Word and PDF reporting.
- Human confirmation for sensitive operations.
- Modular Python architecture.

## Solution Architecture

The following diagram represents the conceptual architecture of the solution. Individual workflows may use different components.

```mermaid
flowchart TD
    A[Media and Text Inputs] --> B[Python Workflow Orchestration]
    B --> C[AI Processing]
    B --> D[Media Processing]
    C --> E[Whisper]
    C --> F[Google Gemini]
    C --> G[ElevenLabs]
    C --> H[OpenAI]
    E --> D
    F --> D
    G --> D
    H --> D
    D --> I[FFmpeg and Image Processing]
    I --> J[Generated Content]
    J --> K[Human Review]
    K --> L[YouTube Publishing]
    L --> M[Analytics and Reporting]
```

## Technology Stack

| Technology | Application |
|---|---|
| Python | Workflow orchestration and automation |
| OpenAI Whisper | Speech recognition and transcription |
| Google Gemini | Generative AI and content analysis |
| OpenAI API | AI-assisted image processing |
| ElevenLabs | Text-to-speech and voice generation |
| FFmpeg / FFprobe | Audio and video processing |
| PyTorch | Machine learning inference |
| Pillow | Image processing |
| rembg | Background removal |
| yt-dlp | Authorized remote media retrieval |
| YouTube Data API | Content publishing |
| YouTube Analytics API | Performance analytics |
| Gmail API | Report distribution |
| OpenPyXL | Spreadsheet generation |
| python-docx | Word document generation |
| ReportLab | PDF reporting |
| unittest | Automated testing |
| pip-audit | Dependency vulnerability assessment |

## Project Metrics

| Indicator | Result |
|---|---:|
| Python application modules | 24 |
| Operational menu options | 29 |
| Automated tests passed | 18/18 |
| Selected functional workflows validated | 5/5 |
| Direct dependencies with pinned versions | 15 |
| Dependency conflicts detected | 0 |
| Known dependency vulnerabilities reported | 0 |

Validation performed on December 14, 2026.

These metrics describe the tested environment and do not establish complete functional coverage or production readiness.

## Installation

### Prerequisites

- Windows with PowerShell.
- Python 3.12.
- FFmpeg and FFprobe available in PATH.
- FFmpeg build with libass support.
- Internet access for dependency installation and workflows that require external services.

Validated environment:

- Python 3.12.0
- FFmpeg / FFprobe 8.1
- PyTorch 2.15.0 CPU
- Windows

GPU acceleration is not required for the validated baseline. CUDA execution has not been validated.

### Setup

```powershell
py -3.12 -m venv .venv

.\.venv\Scripts\python.exe -m pip install -r requirements.txt

New-Item -ItemType Directory -Force -Path input, output

Copy-Item config\keys.example.json config\keys.json

.\.venv\Scripts\python.exe -m unittest discover -s tests -v

.\.venv\Scripts\python.exe main.py
```

Direct dependency versions are pinned. Transitive dependencies are not fully locked, and clean-environment reproducibility has not yet been independently validated.

### Fonts and Media Assets

Montserrat Bold is included under the SIL Open Font License 1.1. See `fonts/OFL.txt`.

Install the font in Windows if required by the selected workflow.

For template-based thumbnails, copy the font to `input/_static/` and provide `thumb_fundo.png`. The `personagem.png` asset is optional.

For slideshow opening and closing workflows, provide `input/apresentador.png`.

Original third-party audiovisual content is not distributed with this repository.

## Configuration

Configure only the credentials required by the selected workflow.

API credentials may be supplied through the local configuration file or supported environment variables:

- GEMINI_API_KEY
- ELEVENLABS_API_KEY
- ELEVENLABS_VOICE_ID
- OPENAI_API_KEY

YouTube and Gmail integrations require a separate OAuth desktop client configured in `config/client_secrets.json`.

Never commit credentials, OAuth tokens, cookies or private media.

External services may incur usage costs.

Optional settings:

- `MEDIA_COOKIES_FILE`: local private cookie file.
- `MEDIA_ALLOW_REMOTE_COMPONENTS=1`: explicit opt-in for yt-dlp remote JavaScript components.
- `MEDIA_CATEGORY_ID`: YouTube category, defaulting to 27 (Education).

## Available Workflows

| Key | Workflow |
|---|---|
| 1 | Text-to-speech audio generation |
| 2 | Shorts subtitles |
| 3 | Long video subtitles |
| 4 | Audio and video transcription |
| 5 | Full production pipeline |
| D | Direct shorts |
| H | Image-backed shorts |
| M | Quick production mode |
| S | Promotional video batch |
| 9 | Interview clipping and Q&A |
| E | Interview to shorts with private upload |
| Q | First interview short without upload |
| V | Append outro |
| R | Simple remote video clipping |
| F | Local video clipping |
| G | Topic-based video clipping |
| Z | AI clip analysis and Word report |
| T | Template-based thumbnail |
| I | AI thumbnail with reference images |
| C | Video compression |
| P | Vertical video conversion |
| 6 | YouTube upload |
| 7 | Channel spreadsheet and email |
| 8 | AI analytics PDF report |
| A | Open input directory |
| B | Open output directory |
| L | Clean input directory |
| K | Clean output directory |
| X | Clear interview cache directory |
| 0 | Exit |

## Testing and Validation

### Automated Tests

Run the regression suite:

```powershell
python -W error::SyntaxWarning -m unittest discover -s tests -v
```

Latest recorded result:

- 18 tests executed.
- 18 tests passed.
- Zero failures or errors.
- Zero reported syntax warnings.
- Execution time: 0.186 seconds.

### Functional Validation

| Workflow | Status |
|---|---|
| Whisper transcription | Passed |
| Remote video clipping | Passed |
| Video compression | Passed |
| Vertical 9:16 conversion | Passed |
| Shorts subtitle generation | Passed |

The remaining workflows have not undergone complete functional validation.

See `docs/validation.md` and `docs/test-results.txt`.

## Security and Privacy

The portfolio edition includes security-oriented controls and validation activities:

- Credential and private media exclusion rules.
- Empty example configuration.
- Private-by-default YouTube uploads.
- Explicit upload and email confirmations.
- Confirmation before directory cleanup.
- Pattern-based secret scanning.
- Banner metadata inspection.
- Dependency compatibility verification.
- Dependency vulnerability assessment.

No known vulnerabilities were reported by pip-audit in the audited environment.

These controls do not constitute an independent security certification or guarantee the absence of vulnerabilities.

Use authorized media, voices and accounts. Review generated content and metadata before publishing.

See `docs/security-audit.md`.

## Known Limitations

- This is a partially validated portfolio edition, not a production release.
- External API integrations and OAuth flows have not been fully validated.
- The complete end-to-end production pipeline remains unvalidated.
- Five workflows (E, Q, V, I and X) were reconstructed from available descriptions. Exact parity with the original implementations cannot be established.
- Persistent interview caching is not implemented.
- Workflow V requires audio streams in both inputs and uses `input/vinheta.mp4`.
- Some temporary filenames require improved isolation.
- Some OAuth scopes require further review.
- GPU acceleration has not been validated.
- Dependency versions are pinned only at the direct dependency level.

## Roadmap

- Complete functional validation of all workflows.
- Validate external API and OAuth integrations.
- Improve temporary file isolation.
- Implement persistent interview caching.
- Review and minimize OAuth scopes.
- Introduce automated integration tests.
- Improve dependency locking and reproducibility.
- Introduce Docker-based deployment.
- Evaluate GPU acceleration and operational costs.

## Licensing

The application source code is licensed under the MIT License. See `LICENSE`.

Montserrat Bold is distributed separately under the SIL Open Font License 1.1.

Third-party libraries and services remain subject to their respective licenses and terms of use.

## About PythonFaz

PythonFaz focuses on Applied AI Engineering, Intelligent Automation, Python development and the practical integration of artificial intelligence into software solutions.

GitHub: https://github.com/PythonFaz

---

PythonFaz | Applied AI Engineering & Intelligent Automation
