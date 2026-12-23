# Isaac Sim, shared by every robot with a container sim SIM=issac (docs/run_contract.md): EULA, release pins,
# refusals, GPU check, install size and the setup script. mk/robot.mk includes it; a second include is empty.
# The robot sets: ROS_DISTRO and RUN_ROBOT before it; ISSAC_BODY_IN_CONTAINER = robot_body as the container sees it.
































ISSAC_REFUSE_SPEC = test -n "$$ISSAC_SPEC" || { echo "FAILED $(RUN_ROBOT) issac: no ISSAC_SPEC for ROS_DISTRO=$(ROS_DISTRO) (Isaac Lab needs python 3.12): use ROS_DISTRO=jazzy; nothing was started"; exit 1; }
ISSAC_REFUSE_EULA = case "$$OMNI_KIT_ACCEPT_EULA" in YES|Y|1) echo "NVIDIA Omniverse EULA: accepted (OMNI_KIT_ACCEPT_EULA=$$OMNI_KIT_ACCEPT_EULA; =NO switches it off)";; *) echo "FAILED $(RUN_ROBOT) issac: Isaac Sim needs NVIDIA's Omniverse EULA accepted (OMNI_KIT_ACCEPT_EULA=YES); nothing was started"; exit 1;; esac
