# Source from interactive Bash with the absolute path to your trusted ITL binary.
# The functions live only in this shell and wrap programs only in this worktree.
if [[ ${BASH_SOURCE[0]} == "$0" || "$-" != *i* || ${1:-} != /* || ! -x ${1:-} ]]; then
    echo "In interactive Bash, source llm-dlc/tools/native-session.sh /absolute/path/to/itl" >&2
    return 2 2>/dev/null || exit 2
fi
if [[ -n ${_itl_native_root+x} || -n ${_itl_native_cli+x} ]] ||
   [[ $(type -t claude) =~ ^(alias|function)$ || $(type -t codex) =~ ^(alias|function)$ ||
      $(type -t agy) =~ ^(alias|function)$ || $(type -t itl_native_off) =~ ^(alias|function)$ ||
      $(type -t _itl_native_launch) =~ ^(alias|function)$ ]]; then
    echo "Existing shell bindings found. Use native_session.py run directly." >&2
    return 2
fi
_itl_native_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P) || return 2
_itl_native_cli=$1
_itl_native_launch() {
    local provider=$1
    shift
    if [[ ! -t 0 || ! -t 1 || $(git rev-parse --show-toplevel 2>/dev/null) != "$_itl_native_root" ]]; then
        command "$provider" "$@"
        return
    fi
    case "${1:-}" in
        --help|-h|--version|-V|-p|--print|exec|app-server|mcp-server|auth|login|logout)
            command "$provider" "$@"
            return ;;
    esac
    python3 -IB "$_itl_native_root/llm-dlc/tools/native_session.py" run --itl "$_itl_native_cli" "$provider" "$@"
}
claude() { _itl_native_launch claude "$@"; }
codex() { _itl_native_launch codex "$@"; }
agy() { _itl_native_launch agy "$@"; }
itl_native_off() {
    unset _itl_native_root _itl_native_cli
    unset -f claude codex agy _itl_native_launch itl_native_off
}
