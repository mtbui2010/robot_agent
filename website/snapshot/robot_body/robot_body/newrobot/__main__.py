

































    try:
        made = new_robot(args.name, args.dir or beside, scan=[beside], slot=args.slot,
                         kind=args.kind)
    except Refused as err:
        print(f"new-robot refused: {err}")
        return 1
    # say what the slot was chosen against
    found = ", ".join(f"{slot} {'/'.join(repos)}" for slot, repos in made.taken.items())
    print(f"made {made.folder} (git, branch main, nothing committed)")
    print(f"port slot {made.slot}; slots seen in use: {found or 'none'} "
          "(only robots checked out beside it or beside robot_body are seen)")
    # make run needs the sibling repos beside it
    if made.folder.parent != beside:
        print(f"note: the sim container mounts only {made.folder.parent}: robot_body, robot_agent "
              "and embodiplan must be in that folder too for make run")
    print(f"next: cd {made.folder} && make help; answer the OPEN questions of docs/ROBOT_CARD.md")
