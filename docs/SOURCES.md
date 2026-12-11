# Official references and verification checklist

Development harness conventions checked against official documentation on Dec 10, 2026. Verify exact installed client behavior in the first session. Merely referencing files does not ensure all clients load them.

- Codex AGENTS.md: https://developers.openai.com/cookbook/examples/codex/iterating-development-workflows-with-codex
- GitHub Copilot repository instructions: https://docs.github.com/en/copilot/how-tos/copilot-in-your-ide/customize-copilot/configure-custom-instructions/add-repository-instructions-in-your-ide
- Copilot support by surface: https://docs.github.com/en/copilot/reference/custom-instructions-support
- Claude Code project instructions: https://code.claude.com/docs/en/overview
- Claude Code settings: https://code.claude.com/docs/en/settings

Implementation verification (not yet performed):
- Openverse API: https://api.openverse.org/v1/ and https://openverse.org/about — validate access, response schema and rate limits.
- Wikimedia Commons: https://www.mediawiki.org/wiki/Extension:CommonsMetadata — validate file-level metadata, exact file/revision, license and restrictions. Source claims are not legal ownership proof.
- License terms: https://creativecommons.org/publicdomain/zero/1.0/legalcode ; https://creativecommons.org/licenses/by/4.0/legalcode ; https://creativecommons.org/licenses/by-sa/4.0/legalcode ; https://creativecommons.org/publicdomain/mark/1.0/
- LangChain: https://docs.langchain.com/oss/python/langchain/models — verify provider integration packages and structured output.
- Gemini editing: https://ai.google.dev/gemini-api/docs/image-generation — verify model ID, account access, costs, and byte output. Prior conversational model IDs were not confirmed; do not pin them.
- OpenAI API: https://developers.openai.com/api/docs — validate selected runtime text and optional image provider.
- Anthropic API: https://platform.claude.com/docs — verify selected reasoning model, capabilities and account access.
- PyInstaller: https://pyinstaller.org/en/stable/operating-mode.html — build on Windows and test on clean machine.
- Course handout: supplied local document; keep personal course materials out of public repo unless permitted.
