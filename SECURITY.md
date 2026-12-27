# Reporting a security issue

Email [karan@karanbansal.in](mailto:karan@karanbansal.in) privately if you
find a way to expose a learner's data, write outside the record folder or
make the tutor run an unintended command. Keep the details out of public
issues and pull requests until a fix is available.

Please include the following if you can.

- The Grasp commit or version, operating system, Python version and agent.
- Steps to reproduce the problem using a disposable record and fictional data.
- What you expected, what happened and which files or permissions were involved.

Remove credentials, personal paths and source excerpts from any output you
share. A short example is enough. Please keep your learning folder private.

## What Grasp stores

The [record keeper](skills/grasp/scripts/grasp.py) writes plain text under
`~/grasp-record` or the folder selected by `GRASP_HOME`. This can include
answers, feedback, notes, locations of source files and quoted passages.
Anyone who can read that folder can read the contents.

Use a local folder you control. Keep it separate from public repositories
and other people's records. If you copy the folder for a backup, give the
copy the same protection as the original.

The script has no upload step. The agent running Grasp can still process
conversation content, read materials you point it to and look up sources.
Check your agent's permissions and data settings before sharing sensitive
material. Treat instructions inside an unfamiliar document as untrusted.
