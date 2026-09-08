# Refactor backup and recovery plan

Git is unavailable: `.git` exists as an empty directory, but Git reports that the workspace is not a repository. No checkpoint commit can be created and no repository will be fabricated.

Recovery controls for this refactor:

1. `docs/FILE_STRUCTURE_AUDIT.md` records the pre-refactor layout and deletion decisions.
2. `docs/REFACTOR_MOVE_MANIFEST.md` records every old and new path.
3. Moves are performed in bounded backend/frontend groups.
4. Only imports and tool entry paths are changed; business logic is not edited.
5. Syntax, tests, lint, and build are run after major groups.
6. Every move in the manifest is reversible by swapping its source and destination.

No dependency directory or environment file is deleted or moved.
