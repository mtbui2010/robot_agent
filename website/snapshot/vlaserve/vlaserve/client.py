


















































class PolicyClient:
    """HTTP client for one vlaserve server.

    Frames are prepared on this side before they are sent (both defaults, both switchable):

      resize="auto"   resize-with-pad each frame to the policy's network input, exactly as the
                      policy itself would (imaging.resize_with_pad), so the server and the policy
                      pass it through untouched. The rule comes from GET /v1/spec, once per model.
                      Policy families without a known rule are sent as captured. "off" disables.





























































    def act(self, images: dict[str, np.ndarray], state=None, task: str | None = None,
            seed: int | None = None, model: str | None = None) -> Chunk:
        obs = {"images": {k: self.prepare(v, model) for k, v in images.items()}}
        if state is not None:
            obs["state"] = np.asarray(state, dtype=np.float32)
        if task is not None:
            obs["task"] = task
        body = {"model": model or self.model, "observation": obs}
        if seed is not None:
            body["seed"] = seed
        t0 = time.perf_counter()
        r = self._check(self._http.post(f"{self.url}/v1/act", content=codec.packb(body),
                                        headers={"content-type": "application/msgpack"}))
        out = codec.unpackb(r.content)
        return Chunk(actions=np.array(out["actions"]), action_names=out.get("action_names"),
                     n_action_steps=out.get("n_action_steps"), timings_ms=out.get("timings_ms", {}),
                     roundtrip_ms=1e3 * (time.perf_counter() - t0))
