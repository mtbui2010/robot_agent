













































































































































    @app.get("/fleet/robots", response_model=list[RobotOut])
    async def robots() -> list[dict]:
        await orch.refresh_robots()
        return orch.robots_view()






    @app.post("/fleet/requests", response_model=RequestOut)
    async def submit(body: RequestIn) -> dict:
        try:
            pid = await orch.submit(body.text, body.lang)
        except PresetActive as e:
            raise HTTPException(409, str(e))
        return {"plan_id": pid, "state": orch.plans[pid].state.value}

































    @app.post("/fleet/stop", response_model=StopOut)
    async def stop() -> dict:
        results = await orch.stop_all()
        return {"results": results, "warnings": [r.warning for r in results if r.warning]}

    @app.post("/fleet/estop", response_model=EstopOut)
    async def estop() -> dict:
        """Emergency stop of every robot; the plans stop too. No body and no check: it must always work."""
        reports = await orch.estop_all()
        return _estop_out(reports, "emergency stop not confirmed; the robot may still be moving")
