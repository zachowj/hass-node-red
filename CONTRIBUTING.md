# Contribution guidelines

Contributing to this project should be as easy and transparent as possible, whether it's:

- Reporting a bug
- Discussing the current state of the code
- Submitting a fix
- Proposing new features

## Github is used for everything

Github is used to host code, to track issues and feature requests, as well as accept pull requests.

Pull requests are the best way to propose changes to the codebase.

1. Fork the repo and create your branch from `main`.
2. If behaviour or options changed, update the documentation in `docs/`.
3. Make sure your code lints (`scripts/lint`, which runs ruff).
4. Test your contribution (`scripts/test`).
5. Open the pull request and fill in the template. Delete the sections that don't apply.

Use [Conventional Commits](https://www.conventionalcommits.org) for the pull request's title and commit messages, such as `fix(sensor): show only the date`. The changelog is built from the title when the pull request is squashed, and from the commit messages when it is rebased. Add `!` before the colon for a breaking change. A check on the pull request fails if the title doesn't match, and runs again when you edit it. It also warns about commit messages that don't match.

## Issue commands

Comment one of these on an issue. The command must be the whole comment.

| Command | Effect | Who can use it |
| --- | --- | --- |
| `/take` or `/assign-me` | Assigns the issue to you, if nobody is assigned yet | Anyone |
| `/sub #12 #15` | Adds those issues as sub-issues of this one | Maintainers |

## Any contributions you make will be under the MIT Software License

In short, when you submit code changes, your submissions are understood to be under the same [MIT License](http://choosealicense.com/licenses/mit/) that covers the project. Feel free to contact the maintainers if that's a concern.

## Report bugs using Github's [issues](../../issues)

GitHub issues are used to track public bugs.
Report a bug by [opening a new issue](../../issues/new/choose); it's that easy!

## Write bug reports with detail, background, and sample code

**Great Bug Reports** tend to have:

- A quick summary and/or background
- Steps to reproduce
  - Be specific!
  - Give sample code if you can.
- What you expected would happen
- What actually happens
- Notes (possibly including why you think this might be happening, or stuff you tried that didn't work)

People _love_ thorough bug reports. I'm not even kidding.

## Use a Consistent Coding Style

Use [ruff](https://docs.astral.sh/ruff/) to make sure the code follows the style: run `scripts/lint`.

## Test your code modification

This custom component is based on [integration_blueprint template](https://github.com/custom-components/integration_blueprint).

It comes with a development environment in a container, easy to launch
if you use Visual Studio Code. Run `scripts/dev` inside it to start a standalone
Home Assistant instance with the integration loaded, using the configuration in
`./config`.

## License

By contributing, you agree that your contributions will be licensed under its MIT License.
