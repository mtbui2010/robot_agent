







































































	switch args[1] {
	case "serve":
		return runServe(args[2:])
	case "run", "predict":
		return runRun(args[2:])
	case "list", "ls":
		return runList(args[2:])
	case "ps":
		return runPs(args[2:])
	case "rm":
		return runRm(args[2:])
	case "pull":
		return runPull(args[2:])
	case "convert":
		return runConvert(args[2:])
	case "check":
		return runCheck(args[2:])
	case "inspect":
		return runInspect(args[2:])
	case "import":
		return runImport(args[2:])
	case "bench":
		return runBench(args[2:])
	case "sensitivity":
		return runSensitivity(args[2:])
	case "optimize":
		return runOptimize(args[2:])
