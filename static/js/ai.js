function predictCrop() {

    let soil = document.getElementById("soil").value;
    let temp = document.getElementById("temp").value;
    let rain = document.getElementById("rain").value;

    let loading = document.getElementById("loading");
    let result = document.getElementById("result");

    result.style.display = "none";
    loading.style.display = "block";

    setTimeout(function () {

        loading.style.display = "none";

        let crop;
        let fertilizer;
        let irrigation;

        if (soil == "Loamy" && temp > 20) {

            crop = "Wheat";
            fertilizer = "Nitrogen Rich Fertilizer";
            irrigation = "Moderate Irrigation";

        }

        else if (soil == "Sandy") {

            crop = "Groundnut";
            fertilizer = "Organic Compost";
            irrigation = "Frequent Irrigation";

        }

        else {

            crop = "Rice";
            fertilizer = "Phosphorus Fertilizer";
            irrigation = "High Water Requirement";

        }

        result.innerHTML =

            "<h3>🌾 Recommended Crop: " + crop + "</h3>" +
            "<p>💊 Fertilizer Suggestion: " + fertilizer + "</p>" +
            "<p>💧 Irrigation Advice: " + irrigation + "</p>";

        result.style.display = "block";

    }, 2000);

}