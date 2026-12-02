import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { transformSync } from "@babel/core";
import swc from "next/dist/build/swc/index.js";
import * as datasetHelpers from "../lib/dataset.js";

// Exercise the installed React Compiler: its memo dependencies run before JSX
// branches, so uncompiled rendering alone would miss the empty-bounds crash.
const source = readFileSync(new URL("../components/forecast/historical-data.js", import.meta.url), "utf8");
const compiled = transformSync(source, {
  filename: "historical-data.js", configFile: false, babelrc: false,
  parserOpts: { plugins: ["jsx"] }, plugins: ["babel-plugin-react-compiler"],
});
await swc.loadBindings();
const { code } = await swc.transform(compiled.code, {
  jsc: { parser: { syntax: "ecmascript", jsx: true }, target: "es2022", transform: { react: { runtime: "automatic" } } },
  module: { type: "commonjs" },
});
const require = createRequire(import.meta.url);
const compiledModule = { exports: {} };
const mocks = {
  "@/lib/dataset": datasetHelpers,
  "@/components/ui/button": { Button: ({ disabled, children, onClick }) => createElement("button", { disabled, onClick, type: "button" }, children) },
  "./date-field": { DateField: ({ id, value, disabled, min, max }) => createElement("input", { id, value, disabled, min, max, type: "date", readOnly: true }) },
};
new Function("require", "module", "exports", code)((name) => mocks[name] || require(name), compiledModule, compiledModule.exports);
const { HistoricalData } = compiledModule.exports;
const config = { start_date: "", end_date: "" };
const render = (dataset) => renderToStaticMarkup(createElement(HistoricalData, { dataset, config, busy: false, onChange() {}, minimumHistory: 30 }));

test("compiled HistoricalData safely renders before upload and without date bounds", () => {
  for (const dataset of [null, undefined, {}, { date_bounds: null }, { requires_mapping: true }]) {
    const markup = render(dataset);
    assert.match(markup, /Historical data/);
    assert.match(markup, /disabled=""/);
  }
});

test("compiled HistoricalData enables dates only for a valid mapped history", () => {
  const markup = render({ date_bounds: { start: "2018-01-01", end: "2018-03-31" } });
  assert.match(markup, /Available: 1 Jan 2018/);
  assert.match(markup, /90 historical days selected/);
  assert.doesNotMatch(markup, /disabled=""/);
  const invalid = render({ date_bounds: { start: "not-a-date", end: "2018-03-31" } });
  assert.match(invalid, /disabled=""/);
});
