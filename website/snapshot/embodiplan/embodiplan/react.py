



























































































        for _ in range(self.max_steps - len(seed_steps)):
            # Build conversation history
            completed_str = "\n".join(
                f"  {i+1}. {s['action']} {s['object']}"
                + (f" → {s['target']}" if s.get("target") else "")
                for i, s in enumerate(steps)
            ) or "  (none yet)"

            user_msg = (
                f"Task: {task}\n\n"
                f"Completed steps so far:\n{completed_str}\n\n"
                f"Current scene observation:\n{initial_obs}\n\n"
                f"Visible objects: {obj_str}\n\n"
                "What is your next Thought and Action? (or Done if finished)"
            )
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": user_msg},
            ]

            try:
                raw, in_tok, out_tok = self._chat(messages, temperature=0.2)
                llm_calls += 1
                total_in  += in_tok
                total_out += out_tok
            except Exception as e:
                thoughts.append(f"[Error] {e}")
                break

            # Extract thought
            tm = re.search(r"Thought:\s*(.+)", raw, re.IGNORECASE)
            if tm:
                thoughts.append(tm.group(1).strip())

            if _is_done(raw):
                break

            step = _parse_action(raw)
            if step:
                steps.append(step)
            else:
                # Couldn't parse — try to continue
                thoughts.append(f"[parse fail] {raw[:80]}")
                break
