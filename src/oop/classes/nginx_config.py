"""Defines NginxConfig, the OOP wrapper around per-student/per-group nginx routing.

All rendering here is this class's own implementation — pure string/YAML
templating with no MySQL or Docker calls — rather than an import from
procedural's `provision_docker.py`, so this class has no dependency on
another paradigm. The rendered output matches procedural's byte-for-byte,
since DESIGN.md requires all three paradigms to produce identical
results and differ only in structure.
"""
import yaml

#: Container slots every student's personal environment gets, per DESIGN.md.
CONTAINER_SLOTS = [f"c{n}" for n in range(1, 10)]

#: Internal port for a student's opt-in WordPress instance — deliberately
#: outside the c1-c9 range so it doesn't cost the student one of their nine
#: general-purpose container slots.
WORDPRESS_PORT = 8010


class NginxConfig:
    """Renders the nginx routing and supporting artifacts for one owner.

    An "owner" is either a student (personal container slots + instruction
    sheet) or a project group (single path-based location block + CI
    workflow). Which set of artifacts applies depends on which render
    method is called.
    """

    def __init__(self, owner_name, config=None):
        """Initialize the renderer for a given owner.

        Args:
            owner_name: The username or group name this config belongs to.
            config: Merged config dict.
        """
        self._owner_name = owner_name
        self._config = config or {}
        self._rendered_blocks = None

    def render_personal_blocks(self, slots=None):
        """Render the student's per-container-slot nginx location blocks.

        Args:
            slots: Container slot names to render; defaults to CONTAINER_SLOTS.

        Returns:
            The rendered nginx config text.
        """
        slots = slots or CONTAINER_SLOTS
        username = self._owner_name
        self._rendered_blocks = "\n".join(
            f"location ~ ^/~{username}/{slot}/ {{ proxy_pass http://{username}_net:800{slot[1:]}/; }}"
            for slot in slots
        )
        return self._rendered_blocks

    def render_instruction_sheet(self, slots=None, wordpress=False):
        """Render the student's instruction sheet.

        Args:
            slots: Container slot names to include; defaults to CONTAINER_SLOTS.
            wordpress: If True, append this student's WordPress instance to the sheet.

        Returns:
            Plain-text instruction sheet content.
        """
        slots = slots or CONTAINER_SLOTS
        username = self._owner_name
        domain = self._config.get("domain", "appdev.itas.ca")
        lines = [f"Docker network: {username}_net", "Container slots:"]
        for slot in slots:
            port = 8000 + int(slot[1:])
            lines.append(f"  {slot}: internal port {port} -> https://{domain}/~{username}/{slot}/")
        if wordpress:
            lines.append(
                f"  wordpress: internal port {WORDPRESS_PORT} -> "
                f"https://{domain}/~{username}/wp/"
            )
        return "\n".join(lines)

    def render_wordpress_block(self):
        """Render the nginx location block routing this student's WordPress instance.

        Returns:
            The rendered nginx config text.
        """
        username = self._owner_name
        return (
            f"location ~ ^/~{username}/wp/ {{ "
            f"proxy_pass http://{username}_net:{WORDPRESS_PORT}/; }}"
        )

    def render_wordpress_compose(self):
        """Render the docker-compose.yml template for this student's WordPress instance.

        Points WordPress at the "username_wp" database (see
        MySQLAccount.provision_wordpress) using the student's own personal
        MySQL account — no separate WordPress credential is generated. The
        student fills in the password from their original credentials
        email; it's never written into this template.

        Resource limits use plain compose keys (`cpus`/`mem_limit`/
        `pids_limit`), not `deploy.resources`, since the latter is a
        swarm-only construct — see DESIGN.md's note on that exact confusion.

        Returns:
            The rendered docker-compose.yml text.
        """
        username = self._owner_name
        compose = {
            "services": {
                "wordpress": {
                    "image": "wordpress:latest",
                    "networks": [f"{username}_net"],
                    "ports": [f"{WORDPRESS_PORT}:80"],
                    "environment": {
                        "WORDPRESS_DB_HOST": self._config.get("mysql_host", "127.0.0.1"),
                        "WORDPRESS_DB_NAME": f"{username}_wp",
                        "WORDPRESS_DB_USER": username,
                        "WORDPRESS_DB_PASSWORD": (
                            "<your MySQL password from your credentials email>"
                        ),
                    },
                    "cpus": self._config.get("container_cpu_limit", "1.0"),
                    "mem_limit": self._config.get("container_memory_limit", "512m"),
                    "pids_limit": self._config.get("container_pids_limit", 100),
                }
            },
            "networks": {f"{username}_net": {"external": True}},
        }
        return yaml.safe_dump(compose, sort_keys=False)

    def render_group_block(self):
        """Render the project group's single path-based nginx location block.

        Returns:
            The rendered nginx config text.
        """
        groupname = self._owner_name
        self._rendered_blocks = (
            f"location ~ ^/{groupname}/ {{ proxy_pass http://{groupname}_net:8000/; }}"
        )
        return self._rendered_blocks

    def render_github_actions_workflow(self):
        """Render the project group's GitHub Actions deploy workflow.

        Triggers on merge to `sprint-*` branches and manual dispatch, then
        SSHes in with the group's deploy key to pull and redeploy, per
        DESIGN.md ("Project group environments").

        Returns:
            The rendered workflow YAML text.
        """
        groupname = self._owner_name
        workflow = {
            "name": f"Deploy {groupname}",
            "on": {"push": {"branches": ["sprint-*"]}, "workflow_dispatch": {}},
            "jobs": {
                "deploy": {
                    "runs-on": "ubuntu-latest",
                    "steps": [
                        {"name": "Deploy via SSH", "run": (
                            f"ssh -i deploy_key {groupname}@$HOST "
                            f"'cd {groupname} && git pull && docker compose up -d --build'"
                        )},
                    ],
                }
            },
        }
        return yaml.safe_dump(workflow, sort_keys=False)
