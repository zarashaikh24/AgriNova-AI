const texts = [
    "Welcome Farmer 👨‍🌾",
    "Improve Your Farm Productivity 🌱",
    "Smart Farming Starts Here 🚜",
    "Technology for Better Agriculture 🌾"
];

let index = 0;

function changeText() {

    document.getElementById("rotatingText").innerText = texts[index];

    index++;

    if (index == texts.length) {
        index = 0;
    }

}

setInterval(changeText, 3000);

const texts = [
    "Welcome Farmer 👨‍🌾",
    "Improve Your Farm Productivity 🌱",
    "Smart Farming Starts Here 🚜",
    "Technology for Better Agriculture 🌾"
];

let index = 0;

function changeText() {
    document.getElementById("rotatingText").innerText = texts[index];
    index++;
    if (index == texts.length) {
        index = 0;
    }
}

setInterval(changeText, 3000);