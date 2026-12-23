


















// Result is the normalized output — a unified schema across tasks.
type Result struct {
	Task            Task             `json:"task"`
	Model           string           `json:"model"`
	Device          string           `json:"device,omitempty"` // "cpu" | "gpu:0" | "gpu:0+trt"
	Hint            string           `json:"hint,omitempty"`   // setup recommendation (e.g. install TRT)
	Detections      []Detection      `json:"detections,omitempty"`
	Masks           []Mask           `json:"masks,omitempty"`
	Grasps          []Grasp          `json:"grasps,omitempty"`
	Classifications []Classification `json:"classifications,omitempty"` // top-K class predictions
	Embeddings      [][]float32      `json:"embeddings,omitempty"`      // one embedding vector per image/input
	DepthMap        []float32        `json:"depth_map,omitempty"`       // row-major HxW relative depth
	DepthWidth      int              `json:"depth_width,omitempty"`
	DepthHeight     int              `json:"depth_height,omitempty"`
	DurationMs      float64          `json:"duration_ms"`

	// Binary-friendly form of the two large float arrays, sent INSTEAD of depth_map /
	// embeddings when the request asks for encoding=base64 (see EncodeArraysBase64): the
	// base64 of the little-endian float32 bytes, row-major. DepthMapBase64 has shape
	// [depth_height, depth_width]; EmbeddingsBase64 has shape EmbeddingsShape = [N, D].
	// numpy.frombuffer(base64.b64decode(s), "<f4").reshape(shape) restores them bit for bit.
	DepthMapBase64   string `json:"depth_map_base64,omitempty"`
	EmbeddingsBase64 string `json:"embeddings_base64,omitempty"`
	EmbeddingsShape  []int  `json:"embeddings_shape,omitempty"`
}







// Detection is a bbox with class + confidence.
// BBox is ALWAYS in ORIGINAL image coordinates: [x, y, w, h] (top-left corner + width/height).
type Detection struct {
	BBox  [4]float64 `json:"bbox"`
	Class string     `json:"class"`
	Conf  float64    `json:"conf"`
}




















































// PredictJSONRequest is the option list of /api/predict (and /api/preprocess). It is the JSON
// body, and it is ALSO the multipart form: every multipart field has the same name as the JSON
// key here (the server fills one from the other by the json tag), so a new option is declared
// once, in this struct. Only the binary parts differ: multipart sends the image and the depth
// map as file parts "image" and "depth", JSON as image_base64 / depth_base64.
// Prompt/Box/Point are optional, for models that need a prompt (SAM box, GroundingDINO text).
type PredictJSONRequest struct {
