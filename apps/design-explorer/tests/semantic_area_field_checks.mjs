// Browser assertions for the shared definition field renderer and its controls.
// The Semantic Area smoke scenario supplies maintained profiles in the page and inspector.
import assert from "node:assert/strict";

export async function verifyFieldDisclosure(page, container) {
  // The supported compact profiles are flat. A bounded renderer probe retains
  // recursive keyboard and expansion coverage without a removed modeler.
  await page.evaluate(async container => {
    const { renderFields, installFieldControls } = await import('/assets/semantic-model/definition_views.js');
    const host = document.createElement('section');
    host.id = 'nested-field-probe';
    host.innerHTML = renderFields([{ name: 'boundary', label: 'Boundary', type: 'object', fields: [
      { name: 'policy', label: 'Policy', type: 'object', fields: [
        { name: 'enabled', label: 'Enabled', type: 'boolean', fields: [], columns: [] },
      ], columns: [] },
    ], columns: [] }]);
    document.querySelector(container).prepend(host);
    installFieldControls(host);
  }, container);
  const structure = await page.$('#nested-field-probe .definition-field-structure');
  const count = await structure.$$eval("details", nodes => nodes.length);
  assert.ok(count > 1, "Exercise a profile with nested structured fields");
  assert.equal(await structure.$$eval("details[open]", nodes => nodes.length), 0);

  const summary = await structure.$("details:has(details) > summary");
  assert.ok(summary, "The independent probe must include a nested field for keyboard coverage");
  await summary.click();

  const rendered = await page.evaluate(async () => {
    const { renderFields } = await import('/assets/semantic-model/definition_views.js');
    const host = document.createElement('div');
    host.innerHTML = renderFields([{name:'situation', label:'Domain Situation', type:'object', required:false,
      description:'Retain the source situation.', content_type:'records', minimum:1, fields:[], columns:[
        {name:'concern',label:'Concern',type:'string',required:true,description:'Concern'},
        {name:'meaning',label:'Domain meaning',type:'references',required:false,
          description:'Explain <why>.',target:'area:concept',values:['one','<two>']},
      ]}, ...['strings','booleans','references','records'].map(content_type => ({
        name:content_type,label:content_type,type:'object',content_type,required:true,fields:[],columns:[],
      }))]);
    return {text:host.textContent, headers:[...host.querySelectorAll('th')].map(n=>n.textContent),
      details:host.querySelectorAll('details').length, injected:host.querySelector('why, two') !== null,
      repeated:host.querySelector('td p')?.textContent === 'Concern'};
  });
  assert.deepEqual(rendered.headers, ['Concern', 'Domain meaning']);
  assert.match(rendered.text, /object, optional/);
  assert.match(rendered.text, /string, required/);
  assert.match(rendered.text, /references, optional/);
  assert.match(rendered.text, /Minimum entries1/);
  assert.match(rendered.text, /Reference targetarea:concept/);
  assert.match(rendered.text, /Explain <why>/);
  assert.match(rendered.text, /one, <two>/);
  assert.doesNotMatch(rendered.text, /Field name|Child fields|Contained collection|Table columns in authored order/);
  for (const type of ['strings','booleans','references','records']) assert.ok(rendered.text.includes(`object of ${type}, required`));
  assert.equal(rendered.details, 5);
  assert.equal(rendered.injected, false);
  assert.equal(rendered.repeated, false);
  assert.equal(await structure.$$eval("details[open]", nodes => nodes.length), 1);
  assert.equal(await structure.$$eval(":scope details[open] details[open]", nodes => nodes.length), 0);

  const child = await structure.$(":scope details[open] details > summary");
  assert.ok(child, "Opening the parent must expose the nested field summary");
  await child.focus();
  await page.keyboard.press("Space");
  assert.equal(await structure.$$eval("details[open]", nodes => nodes.length), 2);

  await (await structure.$('[data-field-expansion="expand"]')).click();
  assert.equal(await structure.$$eval("details[open]", nodes => nodes.length), count);
  assert.equal(await page.$$eval(`${container} .definition-field-structure`, nodes =>
    nodes.slice(1).some(node => node.querySelector("details[open]"))), false);

  const collapse = await structure.$('[data-field-expansion="collapse"]');
  await collapse.focus();
  await page.keyboard.press("Enter");
  assert.equal(await structure.$$eval("details[open]", nodes => nodes.length), 0);
  // Collapsing the tree resets descendants before the reader opens another level.
  await summary.click();
  assert.equal(await structure.$$eval("details[open]", nodes => nodes.length), 1);
  await summary.click();
  await page.$eval('#nested-field-probe', node => node.remove());
}
