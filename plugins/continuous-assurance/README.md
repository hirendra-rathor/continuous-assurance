# Continuous Assurance

Use these skills with Codex or Claude Code to connect the behavior users expect to the design decisions and tests behind it.

- **Design Proposal** takes a proposed change through all six design perspectives before implementation. Your assistant diagrams how the affected parts would work together and identifies a test that would distinguish the new behavior from what the software does today. You can question a rule or revise the plan before approving it. Try “Propose a change that lets a reader edit a saved note.”
- **Explore Design** uses the six perspectives to explain how your system works today. Your assistant follows one case through the code, cites evidence from tests and documentation, and points out what still needs checking. By default, the answer includes a six-perspective overview followed by one or more collaboration diagrams. Try “When a reader reopens the app, where does their saved note come from, and which part of that path do the tests cover?”

The line-counter examples follow the same input through both skills. [Explore the existing behavior](skills/explore-design/references/diagram-examples.md) · [Review the proposed change](skills/design-proposal/references/diagram-examples.md)

## The six design perspectives

Suppose a reader edits a note and expects to find it on their next visit. You and your assistant can follow that one expectation through the design. [Enforcing Design Methodology with Coding Assistants](https://hirendra-rathor.github.io/articles/enforcing-design-methodology-with-coding-assistants/)

| Perspective | Question about the saved note |
| --- | --- |
| Domain | When the reader edits one article's note, what should they see on their next visit? |
| Architecture | How do the library page, article API, and store share responsibility for saving an edit? |
| Subsystem Design | Which component finds the article and writes the revised note? |
| Subsystem Interfaces | What must the page send to the API, and how does it learn that the save succeeded? |
| State Management | How does the revised text stay associated with the right article across restarts? |
| Verification | After saving an edit and restarting the app, does the reader see the revised text beside that same article? |

## Install and invoke the plugin

Install from the repository’s public marketplace with the commands for your assistant.

```sh
# Claude Code
claude plugin marketplace add hirendra-rathor/continuous-assurance
claude plugin install continuous-assurance@continuous-assurance-plugins

# Codex CLI
codex plugin marketplace add hirendra-rathor/continuous-assurance
codex plugin add continuous-assurance@continuous-assurance-plugins
```

In a new Claude Code session, use `/design-proposal` or `/explore-design`. In Codex, type `$` and search for `design-proposal` or `explore-design` in the skill picker. If you’ve already installed a skill named `design-proposal` or `explore-design`, choose the entry with the `continuous-assurance:` prefix to use this plugin’s copy.

Both skills work directly with your repository. The plugin includes their instructions, references, and diagram examples. See [LICENSE](LICENSE) for the MIT license.

## Privacy and support

Read how the skills use your project files in the [plugin privacy policy](PRIVACY.md). For help, open an issue in the public [GitHub Issues tracker](https://github.com/hirendra-rathor/continuous-assurance/issues).
