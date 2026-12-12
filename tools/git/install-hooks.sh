#!/usr/bin/env bash
# Installs tools/git/hook-launcher into $(git rev-parse --path-format=absolute
# --git-common-dir)/hooks as pre-commit and pre-merge-commit; this is what `make
# hooks` runs. The common dir, not the per-worktree .git, so linked worktrees share
# one install. Both names are classified before anything is written, so a foreign
# hook anywhere stops the run with nothing changed.
set -euo pipefail

die() {
	printf '%s\n' "$@" >&2
	exit 1
}

# A hook counts as ours when it carries the launcher's marker line, or is a symlink
# whose target ends in tools/git/pre-commit (the M0 draft installed one).
is_ours() {
	local path="$1" target=""
	if [ -L "$path" ]; then
		target="$(readlink "$path")" || return 1
		case "$target" in
			*/tools/git/pre-commit) return 0 ;;
		esac
	fi
	grep -qF '# yr-remaster hook launcher' "$path"
}

if ! root="$(git rev-parse --show-toplevel)"; then
	printf '%s\n' "install-hooks: not inside a git work tree." >&2
	exit 2
fi
cd "$root"

# While core.hooksPath is set, even to an empty value, git ignores the hooks folder
# we install into, so the launchers would never run. Installing into the configured
# folder instead could make them run in other repositories that share it. `--get`
# exits 1 when the key is unset, which must not trip set -e, hence the if.
if hooks_path="$(git config --get core.hooksPath)"; then
	die "install-hooks: core.hooksPath is set to '$hooks_path', so git would not run the hooks installed here." \
		"Unset it and run make hooks again:" \
		"  git config --unset core.hooksPath   (add --global when it is set globally)"
fi

hooks_dir="$(git rev-parse --path-format=absolute --git-common-dir)/hooks"

for name in pre-commit pre-merge-commit; do
	hook="$hooks_dir/$name"
	# -e alone misses a dangling symlink, so test -L as well.
	if [ ! -e "$hook" ] && [ ! -L "$hook" ]; then
		continue    # free: nothing to displace
	fi
	is_ours "$hook" || die "install-hooks: $hook already exists and is not ours; move it away and run make hooks again."
done

mkdir -p "$hooks_dir"
for name in pre-commit pre-merge-commit; do
	hook="$hooks_dir/$name"
	# rm -f removes a symlink or an old copy without following it.
	rm -f "$hook"
	cp tools/git/hook-launcher "$hook"
	chmod +x "$hook"
	printf '%s\n' "Installed $hook"
done

exit 0
