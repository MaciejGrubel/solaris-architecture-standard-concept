#!/usr/bin/env node
/**
 * layer2_midscene_visual.mjs
 * Warstwa L2: Autonomiczna weryfikacja wizualna UI przy użyciu @midscene/web/playwright.
 * Domyślnie: Vertex AI UE (`europe-west4`, `google/gemini-4-hydrogen`, family=`gemini`).
 * Zero OpenAI, zero publicznego AI Studio, zero telemetrii, izolowany profil /tmp.
 */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';
import { chromium } from 'playwright';
import { PlaywrightAgent } from '@midscene/web/playwright';

function parseArgs(argv) {
  const args = {};
  for (let i = 2; i < argv.length; i++) {
    const key = argv[i];
    if (key.startsWith('--') && i + 1 < argv.length) {
      args[key.slice(2)] = argv[++i];
    }
  }
  return args;
}

function validateEndpointAllowlist(urlStr) {
  let parsed;
  try {
    parsed = new URL(urlStr);
  } catch {
    throw new Error(`SecurityBoundaryViolation: niepoprawny URL modelu '${urlStr}'`);
  }
  const host = (parsed.hostname || '').toLowerCase();
  const forbidden = [
    'api.openai.com',
    'cloud.browser-use.com',
    'anthropic.com',
    'openrouter.ai',
    'generativelanguage.googleapis.com',
  ];
  for (const f of forbidden) {
    if (host.includes(f)) {
      throw new Error(`SecurityBoundaryViolation: zablokowany host '${host}'`);
    }
  }
  const allowedLocal = new Set(['127.0.0.1', 'localhost', '::1']);
  const extra = (process.env.QA_ALLOWED_LAN_HOST || '').trim().toLowerCase();
  if (extra) allowedLocal.add(extra);
  if (allowedLocal.has(host)) return;
  if (/^europe-(?:west[1-9]|central[1-2]|north1)-aiplatform\.googleapis\.com$/i.test(host)) {
    return;
  }
  if (
    host === 'aiplatform.googleapis.com' &&
    /\/locations\/europe-[a-z0-9-]+(?:\/|$)/i.test(parsed.pathname || '')
  ) {
    return;
  }
  throw new Error(`SecurityBoundaryViolation: host '${host}' poza białą listą QA`);
}

async function main() {
  const args = parseArgs(process.argv);
  const suitePath = args.suite;
  const baseUrl = args['base-url'];
  const outDir = args['out-dir'];
  const resultJson = args['result-json'];
  const modelBaseUrl = args['model-base-url'] || process.env.MIDSCENE_MODEL_BASE_URL || '';
  const modelName = args['model-name'] || process.env.MIDSCENE_MODEL_NAME || 'google/gemini-4-hydrogen';
  const modelFamily = args['model-family'] || process.env.MIDSCENE_MODEL_FAMILY || 'gemini';

  if (!suitePath || !baseUrl || !outDir || !resultJson) {
    throw new Error('Wymagane argumenty: --suite --base-url --out-dir --result-json');
  }
  if (!modelBaseUrl) {
    throw new Error('Wymagany jawny --model-base-url lub env MIDSCENE_MODEL_BASE_URL (Vertex AI UE europe-west4).');
  }

  validateEndpointAllowlist(modelBaseUrl);

  // Wymuszenie konfiguracji bez telemetrii i bez chmury SaaS
  process.env.MIDSCENE_MODEL_BASE_URL = modelBaseUrl;
  process.env.MIDSCENE_MODEL_NAME = modelName;
  process.env.MIDSCENE_MODEL_FAMILY = modelFamily;
  if (!process.env.MIDSCENE_MODEL_API_KEY) {
    if (modelBaseUrl.includes('127.0.0.1') || modelBaseUrl.includes('localhost')) {
      process.env.MIDSCENE_MODEL_API_KEY = 'local-offline-fallback';
    } else {
      throw new Error('Brak tokenu MIDSCENE_MODEL_API_KEY (ADC Bearer Token dla Vertex AI UE).');
    }
  }
  process.env.MIDSCENE_REPORT_DIR = path.join(outDir, 'midscene_report');
  process.env.DO_NOT_TRACK = '1';

  fs.mkdirSync(outDir, { recursive: true });
  const suite = JSON.parse(fs.readFileSync(suitePath, 'utf-8'));
  const l2Cfg = suite.layer2_midscene || {};
  const assertions = l2Cfg.visual_assertions || [];
  const vp = l2Cfg.viewport || { width: 1440, height: 900 };

  const profileDir = path.join(os.tmpdir(), `solaris_qa_l2_${crypto.randomBytes(6).toString('hex')}`);
  fs.mkdirSync(profileDir, { recursive: true });

  const startedAt = Date.now();
  const assertionResults = [];
  let summaryNote = null;
  let context = null;

  try {
    context = await chromium.launchPersistentContext(profileDir, {
      headless: true,
      viewport: { width: Number(vp.width), height: Number(vp.height) },
      args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage'],
    });
    const page = context.pages()[0] || (await context.newPage());
    await page.goto(baseUrl, { waitUntil: 'networkidle', timeout: 25000 });
    await page.waitForTimeout(900);

    const shotPath = path.join(outDir, 'l2_midscene_initial.png');
    await page.screenshot({ path: shotPath, fullPage: false });

    const agent = new PlaywrightAgent(page, {
      generateReport: false,
      autoPrintReportMsg: false,
    });

    for (const item of assertions) {
      const aStarted = Date.now();
      const prompt = String(item.prompt || '');
      const expected = item.expected !== undefined ? Boolean(item.expected) : true;
      try {
        const actual = Boolean(await agent.aiBoolean(prompt));
        assertionResults.push({
          id: item.id || `assert_${assertionResults.length + 1}`,
          prompt,
          expected,
          actual,
          passed: actual === expected,
          latency_sec: Number(((Date.now() - aStarted) / 1000).toFixed(2)),
          error: null,
        });
      } catch (err) {
        assertionResults.push({
          id: item.id || `assert_${assertionResults.length + 1}`,
          prompt,
          expected,
          actual: null,
          passed: false,
          latency_sec: Number(((Date.now() - aStarted) / 1000).toFixed(2)),
          error: String(err && err.message ? err.message : err),
        });
      }
    }

    if (l2Cfg.query_summary_prompt) {
      try {
        summaryNote = await agent.aiQuery(String(l2Cfg.query_summary_prompt));
      } catch (err) {
        summaryNote = { error: String(err && err.message ? err.message : err) };
      }
    }
  } finally {
    if (context) {
      await context.close().catch(() => {});
    }
    fs.rmSync(profileDir, { recursive: true, force: true });
  }

  const durationSec = Number(((Date.now() - startedAt) / 1000).toFixed(2));
  const passed =
    assertionResults.length > 0 && assertionResults.every((r) => r.passed && !r.error);

  const result = {
    layer: 'L2_Midscene_Visual_VLM',
    passed,
    duration_sec: durationSec,
    model_name: modelName,
    model_family: modelFamily,
    model_base_url: modelBaseUrl,
    estimated_cost_usd: modelBaseUrl.includes('127.0.0.1') || modelBaseUrl.includes('localhost') ? 0.0 : null,
    assertions: assertionResults,
    visual_summary: summaryNote,
    screenshot: path.join(outDir, 'l2_midscene_initial.png'),
  };

  fs.writeFileSync(resultJson, JSON.stringify(result, null, 2), 'utf-8');
  console.log(JSON.stringify({ layer: 'L2', passed, duration_sec: durationSec, assertions: assertionResults.length }));
  process.exit(passed ? 0 : 1);
}

main().catch((err) => {
  const args = parseArgs(process.argv);
  const errPayload = {
    layer: 'L2_Midscene_Visual_VLM',
    passed: false,
    error: String(err && err.stack ? err.stack : err),
  };
  if (args['result-json']) {
    fs.mkdirSync(path.dirname(args['result-json']), { recursive: true });
    fs.writeFileSync(args['result-json'], JSON.stringify(errPayload, null, 2), 'utf-8');
  }
  console.error(JSON.stringify(errPayload));
  process.exit(1);
});
