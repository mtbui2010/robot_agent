








	"visionserve/internal/cli"

	// Blank-import the model packages so their init() registers a factory in the registry.
	// Adding a new model = add one import line here (do NOT modify other core code).
	_ "visionserve/internal/models/background"
	_ "visionserve/internal/models/classification"
	_ "visionserve/internal/models/clip"
	_ "visionserve/internal/models/depth"
	_ "visionserve/internal/models/detr" // rf-detr + rt-detr
	_ "visionserve/internal/models/efficientsam"
	_ "visionserve/internal/models/grasp"
