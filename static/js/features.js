function showFeature(id) {

    let tabs = document.getElementsByClassName("tab-content");

    for (let i = 0; i < tabs.length; i++) {
        tabs[i].style.display = "none";
    }

    document.getElementById(id).style.display = "block";

}

/* Weather simulation */

function generateWeather() {

    const weather = ["Sunny ☀️", "Rainy 🌧", "Cloudy ☁️", "Windy 🌬"];

    let random = weather[Math.floor(Math.random() * weather.length)];

    document.getElementById("weatherData").innerText = random;

}

/* Crop recommendation */

function recommendCrop() {

    let soil = document.getElementById("soilType").value;

    let crop;

    if (soil == "loamy") {
        crop = "Recommended Crop: Wheat";
    }

    else if (soil == "sandy") {
        crop = "Recommended Crop: Groundnut";
    }

    else {
        crop = "Recommended Crop: Rice";
    }

    document.getElementById("cropResult").innerText = crop;

}

/* Market prices */

function showPrices() {

    let prices = [
        "Wheat : ₹2200 / quintal",
        "Rice : ₹2100 / quintal",
        "Maize : ₹1800 / quintal",
        "Sugarcane : ₹320 / quintal"
    ];

    let list = document.getElementById("priceList");

    list.innerHTML = "";

    prices.forEach(price => {

        let li = document.createElement("li");

        li.innerText = price;

        list.appendChild(li);

    });

}

/* Soil health */

function checkSoil() {

    let health = ["Nitrogen Level: Good", "Phosphorus Level: Medium", "Potassium Level: High"];

    let result = health[Math.floor(Math.random() * health.length)];

    document.getElementById("soilResult").innerText = result;

}