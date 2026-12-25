# Continuous Assurance Toolkit

[![Validation on main](https://github.com/hirendra-rathor/continuous-assurance/actions/workflows/validate-changes.yml/badge.svg?branch=main&event=push)](https://github.com/hirendra-rathor/continuous-assurance/actions/workflows/validate-changes.yml?query=branch%3Amain+event%3Apush)

The Continuous Assurance Toolkit helps teams design, build, and deploy software with coding assistants. Use it to create and maintain a **Design Graph** that connects domain requirements to your system’s architecture, components, and tests. With the **Design Proposal** skill, your coding assistant turns requirements into a design you can review and refine before implementation. The **Explore Design** skill explains how the system works today. Both skills organize the conversation around the [six perspectives](#understand-the-design-method) that define a Design Graph.

To build a system model or explore a Design Graph, start with the [toolkit documentation](docs/README.md).

## Contents

1. **[Design Graph](#design-graph)**
2. **[Design Proposal and Explore Design skills](#design-proposal-and-explore-design-skills)**
3. **[See the skills in action](#see-the-skills-in-action)**
4. **[Install the toolkit or standalone skills](#install-and-update-the-skills)**
   - [4.1. Install the full toolkit](#install-the-full-toolkit)
   - [4.2. Install the standalone plugin from the Claude Directory](#claude-directory)
   - [4.3. Install the standalone plugin from the command line](#using-the-command-line)
   - [4.4. Install the standalone skills with a coding assistant](#using-your-coding-assistant)
5. **[Using the skills](#using-the-skills)**
6. **[Understand the design method](#understand-the-design-method)**

[Privacy and support](#privacy-and-support) · [License](#license)

<a name="design-graph"></a>

## 1. Design Graph

Your coding assistant uses the **Design Graph** skill to build and maintain a **system model** from your repository’s code, tests, and documentation.

You can explore the model’s graph in **Design Explorer**. Your assistant can query it through the toolkit’s MCP server.

See the design graph for [Flask](https://github.com/pallets/flask), an open source python framework to build applications that can serve web requests. It shows how the domain participants and their requirements are organized as a graph. Both deterministic and agentic applications can efficiently query individual facets of the design to iterate on the system design.

[![Flask domain graph linking the application author and the web requester to the same HTTP response goal. Open the full-size screenshot.](assets/design-graph-domain.png)](assets/design-graph-domain.png?raw=true)

[Build and maintain a Design Graph](docs/user/build-and-maintain-a-design-graph.md) · [Inspect a connection](apps/design-explorer/operations.md#inspect-a-connection) · [Query the graph with Python](docs/api/query-a-design-graph.md)

<a name="design-proposal-and-explore-design-skills"></a>

## 2. Design Proposal and Explore Design skills

**Design Proposal** helps you decide how a system should change before implementation. Its overview is a design graph that connects the user’s goals to the affected rules, components, interfaces, and state maintained by the system. The skill proposes tests and connects them to the domain and design so that a reviewer can verify their sufficiency. Collaboration diagrams show how the components would work together.

**Explore Design** explains how a system works today. Ask what a caller sees when an operation fails or who depends on a particular rule. By default, the assistant draws a design graph for that behavior and shows how the components interact. It cites the evidence and identifies open questions.

Both skills can draw these diagrams directly from your repository. With the **Continuous Assurance MCP** plugin, they also consult an existing design graph when available and check it against the current code.

<a name="see-the-skills-in-action"></a>

## 3. See the skills in action

See how **Explore Design** explains [why a line counter ignores piped input](plugins/continuous-assurance/skills/explore-design/references/diagram-examples.md), or follow the **Design Proposal** example below.

### Reading Shelf

A developer asked for a full-stack application where readers could save articles, keep notes, and track their reading progress. Claude Code used the **Design Proposal** skill to plan how to build it.

```text
I would like to develop a full-stack application called Reading Shelf. When I
come across an article I want to read later, I’d like to paste in the link,
give it a title, and save it. Then, when I have time to read, I can open my
library and click the title to get back to the original article.

I often forget why I saved something, so I’d like a place to leave myself a
note. One note per article is plenty, as long as I can edit it later. I’d also
like to keep track of what I’ve started reading. I think “To read”, “Reading”,
and “Read” would cover it. If I leave a note and mark an article “Reading”,
I’d expect to see that note and status again after I restart the app.

I’d like to use Flask to serve the page and a JSON API. Plain HTML, CSS, and
JavaScript are fine for the page, and I’d like to keep my library in a local
SQLite database.

Give me a design proposal.
```

#### Design overview

Claude Code’s design graph for Reading Shelf connects the reader’s goals to the proposed architecture and the tests that would verify the application’s behavior.

![Reading Shelf design overview connecting the reader’s goals to the proposed link rule, API, SQLite table, and tests.](assets/reading-shelf/milestone-1/overview.svg)

#### Component collaboration

For the detailed design, Claude Code showed how the library page calls the Flask API, which uses the library store to save articles to SQLite and read them back.

![Reading Shelf collaboration diagram showing how the browser, Flask API, and SQLite store save and retrieve the Focaccia note and reading status across a restart.](assets/reading-shelf/milestone-1/collaboration.svg)

<a name="install-and-update-the-skills"></a>

## 4. Install the toolkit or standalone skills

Install the [**full toolkit**](#install-the-full-toolkit) to create and maintain a design graph or use a shared graph during development. If you don’t maintain a design graph and don’t have access to a shared one, you can use the standalone **Design Proposal** and **Explore Design** skills. Both work directly from your code and tests.

The **Continuous Assurance** plugin bundles both standalone skills. You can install it from the [Claude Directory](#claude-directory) or [the command line](#using-the-command-line). To install the skills without the plugin, [ask a coding assistant](#using-your-coding-assistant). Choose one method per assistant to avoid duplicate copies.

<a name="install-the-full-toolkit"></a>

### 4.1. Install the full toolkit

On macOS 15+ or Linux, run [`install.sh`](install.sh) to install the [release candidate from PyPI](https://pypi.org/project/continuous-assurance/0.3.0rc3/). You’ll need Python 3.11 or later with `venv` and `ensurepip`. For Windows 11 x64, follow the [Windows installation guide](docs/user/install-toolkit-on-windows.md).

```sh
curl -fsSL https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh | sh -s -- --version 0.3.0rc3
```

[Activate the toolkit environment](docs/user/install-toolkit-on-macos-and-linux.md#activate-the-toolkit-environment) with the command printed by the installer and make sure `claude` or `codex` is on your `PATH`. Then use `ca` to set up the **Continuous Assurance MCP** plugin for your assistant. The plugin connects your assistant to the MCP server and provides all four [skills](#using-the-skills).

If the standalone **Continuous Assurance** plugin is already installed, [switch profiles or uninstall it](docs/user/install-toolkit-on-macos-and-linux.md#32-choose-a-profile-or-resolve-a-conflict) before setup. Disabling it alone won’t resolve the conflict.

| Assistant | Configure | Verify |
| --- | --- | --- |
| Claude Code | `ca setup --assistant claude` | `ca modeler doctor --assistant claude` |
| Codex | `ca setup --assistant codex` | `ca modeler doctor --assistant codex` |

If your team already maintains a system model, [associate it with your clone](docs/user/manage-system-model-workspaces.md#associate-a-shared-model). Otherwise, ask your coding assistant to [build the first graph](docs/user/build-and-maintain-a-design-graph.md#build-the-first-graph). Run `ca browse` from the repository root to open the graph in **Design Explorer**.

[Installation options](docs/README.md#11-set-up-the-toolkit) · [Update on macOS or Linux](docs/user/install-toolkit-on-macos-and-linux.md#update-an-installation) · [Update on Windows](docs/user/install-toolkit-on-windows.md#upgrade-and-recover)

<a name="claude-directory"></a>

### 4.2. Install the standalone plugin from the Claude Directory

Open [**Continuous Assurance**](https://claude.ai/customize/plugins/id/0ffc3154-1a5d-4d11-b8f3-71535b885b93%40anthropic-plugin-directory) in the Claude Directory or search for it under **Plugins → Discover** in Claude Desktop. Select **Add** on the listing from `hirendra-rathor/continuous-assurance`.

Start a new Claude Code session with the [same Claude account](https://support.claude.com/en/articles/14328846-browse-skills-connectors-and-plugins-in-one-directory) to use **Design Proposal** and **Explore Design**.

<a name="using-the-command-line"></a>

### 4.3. Install the standalone plugin from the command line

The **Continuous Assurance** plugin includes **Design Proposal** and **Explore Design**. Run the command for your assistant in a terminal to install the plugin from this repository’s `main` branch. Run it again to update the plugin.

#### Claude Code

This command requires [Claude Code 2.1.292 or later](https://code.claude.com/docs/en/plugins/install#add-and-install-from-your-shell).

```sh
claude plugin install continuous-assurance --marketplace hirendra-rathor/continuous-assurance && claude plugin marketplace update continuous-assurance-plugins && claude plugin update continuous-assurance@continuous-assurance-plugins --scope user
```

#### Codex

```sh
codex plugin marketplace add hirendra-rathor/continuous-assurance && codex plugin marketplace upgrade continuous-assurance-plugins && codex plugin add continuous-assurance@continuous-assurance-plugins
```

<a name="using-your-coding-assistant"></a>

### 4.4. Install the standalone skills with a coding assistant

Paste this prompt into a local Codex or Claude Code session to install **Design Proposal** and **Explore Design** for all your projects. You can paste it again to update them.

Your assistant needs access to GitHub and permission to write to the skills directory for your account. You don’t need a separate command-line client.

```text
Install or update the Design Proposal and Explore Design skills from
https://github.com/hirendra-rathor/continuous-assurance

Use the latest version from the main branch. The skills are in
plugins/continuous-assurance/skills/design-proposal and
plugins/continuous-assurance/skills/explore-design.

First check whether the Continuous Assurance plugin already provides
these skills. If it does, leave it in place, do not install duplicate
copies, and tell me how to update the plugin.

Otherwise, install both in the skills directory for my account so I can
use them across my projects. Include all files and subdirectories
belonging to each skill.

If either skill is already installed there, check for local
customizations before updating it. If you find any or cannot tell
whether a change is mine, leave that skill untouched and ask me how
to proceed. Wait for my answer before changing it.

Verify the installation and tell me how to use the skills.
```

<a name="using-the-skills"></a>

## 5. Using the skills

Start a new session in your project. If you installed or updated the standalone **Continuous Assurance** plugin in Claude Code, you can also run `/reload-plugins` in your current session.

Type `/` in Claude Code or `$` in Codex, then search by the short name shown in the table. Select the matching skill from the menu.

If several skills share a short name, use the plugin prefix to tell them apart. For example, select `continuous-assurance-mcp:design-proposal` for the full toolkit or `continuous-assurance:design-proposal` for the standalone plugin.

| Skill | Claude Code | Codex | Example request |
| --- | --- | --- | --- |
| Design Proposal | `/design-proposal` | `$design-proposal` | Let readers tag articles and filter their library by tag. |
| Explore Design | `/explore-design` | `$explore-design` | What happens when I save the same link twice? |
| Design Graph | `/design-graph` | `$design-graph` | Build a design graph for this repository. If one already exists, update it to the current commit. |
| Trace Modeling | `/trace-modeling` | `$trace-modeling` | Show me the steps you took to understand the system’s design when you built the graph. |

### Try the skills on different codebases

Once you’ve [installed the toolkit or standalone skills](#install-and-update-the-skills), you can try them on any of these projects.

| Repository | Description | Walkthrough |
| --- | --- | --- |
| [Reading Shelf](https://github.com/hirendra-rathor/example-reading-shelf) | A **full-stack web application** where readers save article links, add notes, and organize articles into collections. | [Walkthrough](https://hirendra-rathor.github.io/examples/reading-shelf/) |
| [Movie Seats](https://github.com/hirendra-rathor/example-movie-seats) | A **booking service** whose JSON API lets clients hold a group of seats for a screening, then confirm or cancel the reservation. | [Walkthrough](https://hirendra-rathor.github.io/examples/movie-seats/) |
| [Retry Kit](https://github.com/hirendra-rathor/example-retry-kit) | A **Python library** that lets callers choose which exceptions trigger a retry, how many attempts to allow, and how long to wait between attempts. | [Walkthrough](https://hirendra-rathor.github.io/examples/retry-kit/) |

<a name="understand-the-design-method"></a>

## 6. Understand the design method

Design Graph, Design Proposal, and Explore Design use the same six perspectives. They give developers, architects, and reviewers a shared vocabulary for following a user’s requirement through the system to a test that checks it. To better understand the design methodology, read [Enforcing Design Methodology with Coding Assistants](https://hirendra-rathor.github.io/articles/enforcing-design-methodology-with-coding-assistants/).

![Six perspectives for planning and review, from the intentions and rules behind a capability to the components, interfaces, and state that support it and the tests that verify it.](assets/design-methodology.svg)

## Privacy and support

For help, [open a GitHub issue](https://github.com/hirendra-rathor/continuous-assurance/issues). The [privacy policy](plugins/continuous-assurance/PRIVACY.md) explains how your project files and support requests are handled.

## License

The Continuous Assurance Toolkit is distributed under the [MIT License](LICENSE).
