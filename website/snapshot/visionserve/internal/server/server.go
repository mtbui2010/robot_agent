











































































	mux.HandleFunc("GET /api/health", s.handleHealth)
	mux.HandleFunc("GET /api/models", s.handleModels)
	mux.HandleFunc("POST /api/load", s.handleLoad)
	mux.HandleFunc("POST /api/unload", s.handleUnload)
	// Whole-body caps (see limitBody): an image + a depth map + form fields for the multipart
	// routes, a raw tensor for infer_tensor, several template images for templates.
	const formBody = maxImageBytes + maxTensorBytes + 1<<20
	mux.HandleFunc("POST /api/predict", limitBody(formBody, s.handlePredict))
	mux.HandleFunc("POST /api/infer_tensor", limitBody(maxTensorBytes+1<<20, s.handleInferTensor))
	mux.HandleFunc("POST /api/preprocess", limitBody(maxImageBytes+1<<20, s.handlePreprocess))
	mux.HandleFunc("POST /api/explain", limitBody(maxImageBytes+1<<20, s.handleExplain))
	mux.HandleFunc("POST /api/templates", limitBody(8*maxImageBytes, s.handleTemplateRegister))
	mux.HandleFunc("GET /api/templates", s.handleTemplateList)
	mux.HandleFunc("DELETE /api/templates/{name}", s.handleTemplateDelete)
