# Security

WhoBrokeKit runs the code of the repository it analyzes, including setup commands from
`whobroke.toml`, with your permissions and **no sandbox**. Only use it on code you trust.
In GitHub Actions, use the `pull_request` trigger, never `pull_request_target`.

## Reporting a problem
Please do not open a public issue for a security problem. Use **Security → Report a vulnerability**
on this repository. Include the version, the steps and the effect. Only the latest version is supported.
