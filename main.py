#!/usr/bin/env python3
"""
Job Application Pipeline — CLI Entry Point

Usage:
  # Trigger Phase A (detect job, save state, print clarification questions)
  python3 main.py "Apply to this job at Stripe: https://linkedin.com/jobs/12345"

  # Trigger Phase B (after receiving user reply, run background pipeline)
  python3 main.py "3 more formal"

  # Force Phase A (trigger) regardless of pending state
  python3 main.py --trigger "Apply to this: [url] company Revolut"

  # Force Phase B (execute pipeline) from state file
  python3 main.py --execute /tmp/jap-state.json

  # Run pipeline synchronously (no background process)
  python3 main.py --sync "3"

  # Parse a message and detect intent
  python3 main.py --detect "Write a cover letter for N26"
"""

import sys
import os

# Allow running from project root
sys.path.insert(0, os.path.dirname(__file__))

from pipeline.orchestrator import (
    is_job_trigger,
    is_clarification_reply,
    has_recent_state,
    handle_trigger,
    handle_clarification_reply,
    execute_pipeline,
    _format_results,
    STATE_FILE,
)


def main():
    args = sys.argv[1:]

    if not args:
        print(__doc__)
        sys.exit(0)

    # --execute <state_file>: run full pipeline (called by background subprocess)
    if args[0] == '--execute':
        sf = args[1] if len(args) > 1 else STATE_FILE
        results = execute_pipeline(sf)
        print(_format_results(results))
        return

    # --trigger <message>: force Phase A
    if args[0] == '--trigger':
        msg = ' '.join(args[1:])
        print(handle_trigger(msg))
        return

    # --sync <reply>: Phase B, synchronous (no background)
    if args[0] == '--sync':
        reply = ' '.join(args[1:])
        print(handle_clarification_reply(reply, background=False))
        return

    # --detect <message>: just show what phase would be triggered
    if args[0] == '--detect':
        msg = ' '.join(args[1:])
        trigger = is_job_trigger(msg)
        reply = is_clarification_reply(msg)
        state = has_recent_state()
        print(f'is_job_trigger:         {trigger}')
        print(f'is_clarification_reply: {reply}')
        print(f'has_recent_state:       {state}')
        if state and reply:
            print('→ Would handle as: Phase B (clarification reply)')
        elif trigger:
            print('→ Would handle as: Phase A (new trigger)')
        else:
            print('→ Would NOT handle (not a job application message)')
        return

    # Default: auto-detect from message
    msg = ' '.join(args)

    # Phase B: clarification reply (if state exists)
    if has_recent_state() and is_clarification_reply(msg):
        print(handle_clarification_reply(msg, background=False))
        return

    # Phase A: new job trigger
    if is_job_trigger(msg):
        print(handle_trigger(msg))
        return

    print(f'Not a job application message: {msg!r}', file=sys.stderr)
    print('Use --detect to debug intent detection.', file=sys.stderr)
    sys.exit(1)


if __name__ == '__main__':
    main()
