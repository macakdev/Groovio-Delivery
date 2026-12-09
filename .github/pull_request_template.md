## What and why

<!-- One behaviour per PR. Link the issue; numbers from a real run if the change came from one. -->

## Checklist

- [ ] Tests green, `claude plugin validate .` clean
- [ ] New labels in every `locale/*.json`, `python3 -I scripts/language.py check` ok
- [ ] Both doc backends (Markdown folder, Claude Doc) considered
- [ ] README tables, `ship:` example and CHANGELOG updated for new keys, scripts or hooks
- [ ] The wiki page of every skill, agent or script whose behaviour changed (`wiki/`), and a page for anything new
- [ ] No project names, personal paths or real data
- [ ] Evals run (which cases, which model) or why not, when trigger text or a procedure changed
