/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#090909",
        panel: "#111111",
        crimson: "#e52b43",
      },
    },
  },
  plugins: [],
}
