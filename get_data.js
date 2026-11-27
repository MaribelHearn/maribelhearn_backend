const fs = require("fs/promises");
const path = require("path");
const { exit } = require("process");
const { parse } = require("./thrpy-parser");
const { exec } = require("node:child_process");

async function parseReplay(file) {
	const buffer = await fs.readFile(file);
	const result = parse(buffer);
	return result;
}

function diffIdNC(difficulty) {
	return ({
		"EASY": 0,
		"NORMAL": 1,
		"HARD": 2,
		"LUNATIC": 3,
		"EXTRA": 4
	})[difficulty];
}

function shotIdNC(shot) {
	return ({
		"REIMUA": 0,
		"REIMUB": 1,
		"MARISAA": 2,
		"MARISAB": 3
	})[shot];
}

const file = process.argv[2];

exec(`./thrpy ${file}`, (error, stdout, stderr) => {
	// All replays except EoSD:NC
	if (error || stderr || stdout.charAt(0) !== '{' || JSON.parse(stdout).version !== "VERSION_NEW_CLASSIC") {
		parseReplay(file).then(data => {
			console.log(`{"game": "${data.game}", "difficulty": ${data.difficulty}, "shot": "${data.shot}", "season": ${data.season || 0}, "subshot": ${data.subshot || 0}, "route": "${data.final || data.route || 0}", "stones": [${data.stones || 0}], "score": ${data.score}, "date": "${data.date.toISOString().split('T')[0]}"}`);
			exit(0);
		}).catch(err => {
			console.error(err);
			exit(1);
		});
	}
	// EoSD:NC replay
	else {
		const data = JSON.parse(stdout);

		if (data.mode === "MODE_SPELL_PRACTICE" || data.mode === "MODE_CHALLENGE") {
			console.error("Spell Practice mode and Challenge mode are not supported");
			exit(1);
		}

		data.name = data.name.trim();
		data.shot = shotIdNC(data.shot);
		data.difficulty = diffIdNC(data.difficulty);
		data.date = new Date(data.date).toISOString().split('T')[0];
		console.log(`{"game": "th06nc", "difficulty": ${data.difficulty}, "shot": "${data.shot}", "season": 0, "subshot": 0, "route": "0", "stones": [0], "score": ${data.score}, "date": "${data.date}"}`);
		exit(0);
	}
});
