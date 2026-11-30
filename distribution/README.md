# Continuous Assurance

Use these two skills in a project open in Codex or Claude Code.

- **Explore Design** traces an existing behavior through the code and cites the evidence. Try “When this operation fails, what does its caller receive?”
- **Design Proposal** helps you decide how a system should change and what would verify the change. Try “Propose a change that lets a reader edit a saved note.”

After adding the local `continuous-assurance-plugins` marketplace, install the plugin with your assistant's CLI.

```sh
# Codex
codex plugin add continuous-assurance@continuous-assurance-plugins

# Claude Code
claude plugin install continuous-assurance@continuous-assurance-plugins
```

In Codex, select `continuous-assurance:ca-explore-design` or `continuous-assurance:ca-design-proposal` from the skill picker. In Claude Code, use `/continuous-assurance:ca-explore-design` or `/continuous-assurance:ca-design-proposal`.

Both skills work directly with your repository. The plugin includes their instructions, references, and diagram examples. See [LICENSE](LICENSE) for the MIT license.
