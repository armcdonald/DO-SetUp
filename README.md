# DO-SetUp

Annual setup and maintenance tooling for the shared DigitalOcean droplet used by the ITAS program. This is admin infrastructure, run by program staff — not a course project or student exercise.

> **Disclaimer:** This project was built for a specific administrative need — standing up and refreshing shared infrastructure each year for the Information Technology and Applied Systems (ITAS) diploma program at Vancouver Island University (VIU). It reflects the constraints and scale of that program (~75 students, no DNS/Cloudflare control, no host root access for students). It is **not** a generic, drop-in solution for other programs, organizations, or production environments. Anyone reusing it should expect to re-evaluate the assumptions below for their own situation.

## What this is

Each year, admins need to stand up a shared environment on the droplet: student accounts, isolated spaces for containers and static sites, working HTTPS, and a way to add or remove students without hand-managing certificates or port assignments one at a time.

This project sets up one droplet with a single reverse proxy in front of everything, so no one needs to touch certificates or public ports per account. Each account gets an isolated Docker network for containers and a folder for static content, and the proxy routes public traffic to the right place based on subdomain or path. The result is something admins can stand up at the start of a term and tear down or refresh at the end of it, with minimal manual work either way.

Several ITAS courses use this droplet, DevSecOps among them, but the project exists to serve the admin task of running the shared infrastructure — not any one curriculum.

## Who it's for

ITAS program admins responsible for setting up, maintaining, and refreshing this shared environment year to year. Familiarity with Docker and basic Linux is assumed; deep networking or sysadmin knowledge is not required to operate it day-to-day.

## How it works, at a high level

- One reverse proxy (nginx) is the only thing exposed to the internet. It handles all HTTPS traffic and certificates, so no student ever generates or submits a key.
- Each student gets an isolated Docker network for their own containers, so port numbers can be reused across students without collisions.
- Static websites are served per-student (e.g. `appdev.itas.ca/~studentlogin`) via an SFTP-only upload account — no shell access required.
- Student accounts, Docker networks, and routing config are created by provisioning scripts rather than by hand, so adding or removing a student is a repeatable, scripted step.

## Design

Full technical design — infrastructure, accounts, provisioning scripts, YAML formats, student-facing setup — is in [DESIGN.md](DESIGN.md).

## Status

Design is finalized; provisioning scripts and the compose setup are built out. Testing is mostly complete; however bugs are likely in this early version.

## License

See [LICENSE](LICENSE).
