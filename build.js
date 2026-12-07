/**
 * build.js — Production build script for the University of Kamalia (UKM) chatbot widget.
 *
 * Minifies and bundles the Web Component widget into a single, standalone
 * production file directly served by the backend:
 *   - frontend/chatbot-widget.min.js
 *
 * Usage:
 *   node build.js        (or: npm run build)
 *   node build.js --watch
 */

const esbuild = require("esbuild");
const fs = require("fs");
const path = require("path");

const SRC_FILE = path.join(__dirname, "frontend", "widget.js");
const FRONTEND_OUT = path.join(__dirname, "frontend", "chatbot-widget.min.js");

const isWatch = process.argv.includes("--watch");

const BANNER = `/* University of Kamalia (UKM) AI Chatbot Widget | Production Standalone Bundle */`;

async function runBuild() {
  /** @type {import("esbuild").BuildOptions} */
  const buildOptions = {
    entryPoints: [SRC_FILE],
    outfile: FRONTEND_OUT,
    bundle: true,
    minify: true,
    minifyWhitespace: true,
    minifyIdentifiers: true,
    minifySyntax: true,
    sourcemap: false,
    target: ["es2018", "chrome70", "firefox78", "safari13", "edge79"],
    format: "iife",
    charset: "utf8",
    legalComments: "none",
    banner: { js: BANNER },
    logLevel: "info",
  };

  if (isWatch) {
    const ctx = await esbuild.context(buildOptions);
    await ctx.watch();
    console.log("\n🔄  Watching for changes in frontend/widget.js …\n");
  } else {
    const startTime = Date.now();
    await esbuild.build(buildOptions);

    const stats = fs.statSync(FRONTEND_OUT);
    const sizeKB = (stats.size / 1024).toFixed(2);
    const duration = Date.now() - startTime;

    console.log("\n=======================================================");
    console.log(" UKM AI CHATBOT WIDGET - PRODUCTION BUILD SUCCESSFUL");
    console.log("=======================================================");
    console.log(`📦 Bundle:      frontend/chatbot-widget.min.js (${sizeKB} KB)`);
    console.log(`⏱️  Build Time:  ${duration}ms`);
    console.log("\nDrop-in HTML embed snippet:");
    console.log(`-------------------------------------------------------`);
    console.log(`<script src="https://ai.ukm.edu.pk/chatbot-widget.min.js"`);
    console.log(`        data-api-url="https://ai.ukm.edu.pk"`);
    console.log(`        data-site-key="ukm_live_widget_key_2026"`);
    console.log(`        data-bot-name="UKM Assistant"`);
    console.log(`        data-university-name="University of Kamalia"`);
    console.log(`        defer>`);
    console.log(`</script>`);
    console.log("=======================================================\n");
  }
}

runBuild().catch((err) => {
  console.error("❌  Build error:", err);
  process.exit(1);
});
