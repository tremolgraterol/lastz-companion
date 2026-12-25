# Security Policy

## Supported Versions

Only the latest release in the `1.0.x` line receives security fixes and signed installer updates.

| Version | Supported |
| ------- | :-------: |
| Latest `1.0.x` | :white_check_mark: |
| Older releases | :x: |

## Reporting a Vulnerability

Please **do not** report security vulnerabilities through public GitHub Issues, Discussions, or Pull Requests.

Instead, report them privately using GitHub's **Private Vulnerability Reporting**:

1. Go to the **Security** tab of this repository.
2. Click **Report a vulnerability** (under *Advisories*).
3. Include a clear description of the issue, steps to reproduce, affected version, and potential impact.

You can expect an initial acknowledgment within **72 hours** and a status update once the issue is verified.

## Security Model & Scope

- **100% local execution:** `lastz-companion` runs locally on the user's Windows machine. It does not require API keys, external servers, or cloud accounts, and does not send telemetry.
- **Local storage:** Alliance metrics, presence logs, and configuration stay locally in `ranking/lastz.db` and `config.json`.
- **Signed releases:** Official Windows installers published on GitHub Releases are Authenticode-signed via [SignPath Foundation](https://signpath.org/) directly from GitHub Actions. Always verify the signature and download only from the official Releases page.
- **Out of scope:** Third-party software (such as LM Studio or downloaded LLM weights) and game-publisher Terms of Service enforcement.

---

## Política de seguridad (Español)

Si encuentras una vulnerabilidad de seguridad en `lastz-companion`, **no abras un Issue público**. Repórtala de forma privada desde la pestaña **Security → Report a vulnerability** de este repositorio indicando versión afectada, pasos para reproducir e impacto. Responderemos en un plazo estimado de **72 horas**.

- Solo la última versión `1.0.x` recibe correcciones de seguridad.
- La aplicación corre 100% local en tu PC (sin telemetría ni servidores externos) y los instaladores oficiales se firman desde GitHub Actions mediante SignPath Foundation.
