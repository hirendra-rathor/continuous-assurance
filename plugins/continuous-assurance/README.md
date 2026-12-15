# Continuous Assurance

Continuous Assurance gives you a consistent way to work with Codex or Claude Code to connect the goals and rules of your domain to the system’s architecture, its implementation, and the tests that verify its behavior.

**Design Proposal** starts with an outcome you want. Tell your assistant what people should be able to do, and it drafts a proposal using all six design perspectives. It diagrams how the parts of the system would work together and identifies a test that would distinguish the proposed behavior from what happens today. You can review and revise the design together before implementation.

**Explore Design** helps you understand how your system works today and what a change might affect. Ask about an operation, and your assistant traces it through the code to show which component applies a rule, what information changes, and what the caller sees on success or failure. It cites code, tests, and documentation and points out where the evidence leaves a question open. By default, you get a six-perspective overview followed by diagrams showing how the parts work together.

## The six design perspectives

Each perspective looks at the same behavior from a different angle. Together, they connect what people need from the software to what you can observe when it runs.

| Perspective | What it describes |
| --- | --- |
| **Domain** | Who the software serves, what they need to accomplish, and the concepts and rules that shape their work. |
| **Architecture** | How the system is organized into subsystems, what each is responsible for, and how they work together and interact with people or systems outside its boundary. |
| **Subsystem Design** | How the components inside each architectural subsystem carry out its responsibilities and which component makes each decision. |
| **Subsystem Interfaces** | How one component uses another, what information passes between them, and how they communicate results or errors. |
| **State Management** | What information the system keeps, how that information changes, and what needs to survive between operations or after a restart. |
| **Verification** | Which tests exercise a behavior, what result each test checks, and what that result tells you about the original requirement. |

For more about the method, read [Enforcing Design Methodology with Coding Assistants](https://hirendra-rathor.github.io/articles/enforcing-design-methodology-with-coding-assistants/).

## Worked examples

Both skills follow the same input through a command-line tool that counts lines. [Explore why the line counter fails on piped text](skills/explore-design/references/diagram-examples.md), then [read the design proposal to support that input](skills/design-proposal/references/diagram-examples.md).

## Get started

Follow the [installation and update instructions](https://github.com/hirendra-rathor/continuous-assurance/blob/main/README.md#install-and-update-the-skills) to install both skills through your coding assistant or manage them as a plugin from the command line.

## Privacy and support

The [plugin privacy policy](PRIVACY.md) explains how the skills use your project files. For help, [open a GitHub issue](https://github.com/hirendra-rathor/continuous-assurance/issues).

## Terms of use

The [MIT License](LICENSE) covers the Continuous Assurance skills. When you use them with Claude or Codex, your assistant provider’s terms also apply.
