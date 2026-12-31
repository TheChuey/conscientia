// a color that styles/index.css sets for day and for night mode
const themed = (name) => `rgb(var(--${name}) / <alpha-value>)`

/** @type {import('tailwindcss').Config} */
module.exports = {
	prefix: 'tw-',
	important: false,
    corePlugins: {
        preflight: false, // disable default styling
    },
	content: [
        "./src/**/*.{js,jsx,ts,tsx}",
	],
	theme: {
		extend: {
			// The default colors that get another value at night. White text and strong backgrounds stay as they are.
			backgroundColor: {
				primaryBg: themed("panel"),
				canvas: themed("canvas"),
				white: themed("surface"),
				gray: {100: themed("muted")},
				blue: {50: themed("blue-tint")},
				orange: {50: themed("orange-tint")},
				purple: {50: themed("purple-tint")},
				red: {50: themed("red-tint")}
			},
			textColor: {
				canvasLabel: themed("canvas-label"),
				black: themed("ink"),
				gray: {500: themed("ink-faint"), 600: themed("ink-soft"), 700: themed("ink-strong"), 800: themed("ink")},
				blue: {600: themed("blue-ink"), 700: themed("blue-ink-strong")},
				purple: {700: themed("purple-ink-strong")},
				red: {500: themed("red-ink"), 600: themed("red-ink-strong"), 700: themed("red-ink-strong")},
				green: {700: themed("green-ink")},
				orange: {700: themed("orange-ink")}
			},
			borderColor: {
				gray: {300: themed("line"), 400: themed("line-strong"), 500: themed("line-heavy")}
			}
		},
	},
	plugins: [],
}
