











































# RUNNING only when both servers answer
RUN_API_HOST = $(API_HOST_PROBE)
define RUN_SPEC_mujoco
$(call RUN_SPEC_API,$(RUN_ROBOT),mujoco)
$(call RUN_SPEC_SERVICE,service,http://127.0.0.1:$(SCENE_PORT))
note=$(if $(API_HOST_OPEN),API on the network,loopback only)
$(call RUN_SPEC_ROS,$(CURDIR)/sim/out/ros_status_$(SCENE_PORT).txt)
log=$(SIM_CONTAINER):$(BOX_SIM_OUT)/api_$(PORT)_$(ROS_DISTRO).log
stop=$(call SIM_STOP_WORDS,mujoco)
timeout=60
$(call API_REPORT,$(or $(API_HOST_NOW),127.0.0.1))
endef
