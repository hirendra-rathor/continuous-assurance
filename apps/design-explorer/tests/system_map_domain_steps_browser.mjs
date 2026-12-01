// Browser tests for the Domain and design reading steps, custom selections, step-local reset,
// primary-kind markers, navigation restoration, keyboard focus, and narrow-screen controls. These use
// the captured corpus and real reader provided by the System Map browser suite.
import assert from 'node:assert/strict';

const stepButton = id => `[data-map-focus="reading-step:${id}"]`;
const kinds = page => page.$$eval('.map-design-kinds input[data-facet-kind]:checked', nodes => nodes.map(node => node.dataset.facetKind).sort());
const settle = page => page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));

export async function checkDesignSteps(page, screenshot) {
  const purpose = 'domain:purpose-and-scope', required = 'domain:required-capabilities';
  const context = 'architecture:system-context', participants = 'architecture:architectural-participants';
  const runtime = 'architecture:runtime-units', interfaces = 'subsystem-interfaces:interfaces', exchanges = 'subsystem-interfaces:exchanges';
  const components = 'subsystem-design:components', local = 'subsystem-design:local-capabilities';
  const state = 'state-management:state-elements', configuration = 'subsystem-design:configuration-controls';
  const sequences = {
    'high-level': [
      ['context', [purpose, context], context], ['participants', [context, participants], participants],
      ['responsibilities', [participants, required], required], ['interfaces', [participants, interfaces], interfaces],
      ['exchanges', [interfaces, exchanges], exchanges], ['runtime', [participants, runtime], runtime],
    ],
    'low-level': [
      ['components', [participants, components], components], ['local-capabilities', [components, local], local],
      ['exchanges', [local, exchanges], exchanges], ['state', [local, state], state],
      ['configuration', [local, configuration], configuration],
    ],
  };
  for (const [mode, steps] of Object.entries(sequences)) {
    await page.click(`[data-map-focus="design:${mode}"]`);
    await page.click(stepButton(steps[0][0]));
    const available = await page.$$eval('.map-design-kinds input[data-facet-kind]', nodes => nodes.map(node => node.dataset.facetKind));
    assert.equal(await page.$(stepButton('previous')), null);
    for (const [index, [id, expected, primary]] of steps.entries()) {
      if (index) { await page.focus(stepButton(id)); await page.keyboard.press('Enter'); }
      if (await page.$('[data-map-focus="Reset this step"]:enabled')) await page.click('[data-map-focus="Reset this step"]');
      assert.equal(await page.$eval('.ca-system-map', root => root.dataset.readingStep), id);
      assert.deepEqual(await kinds(page), [...expected].sort());
      assert.deepEqual(await page.$$eval('.map-design-kinds input[data-facet-kind]', nodes => nodes.map(node => node.dataset.facetKind)), available);
      assert.equal(await page.$('[aria-label="Interface summaries"]'), null);
      assert.equal(await page.$eval(stepButton(id), node => node.getAttribute('aria-current')), 'step');
      assert.equal(await page.$('.map-reading-selection'), null);
      const marked = await page.$$eval('.map-reading-primary', nodes => nodes.map(node =>
        window.designReview.view.scene.nodes[node.dataset.facetId].facet_kind));
      assert(marked.length > 0 && marked.every(kind => kind === primary));
      assert.deepEqual(await page.$$eval('.map-reading-kind-marker', nodes => nodes.map(node =>
        node.closest('label').querySelector('input').dataset.facetKind)), [primary]);
      assert(await page.$$eval('.map-reading-primary-label', nodes => nodes.every(marker => {
        const header = marker.closest('[data-facet-header]'), badge = marker.getBoundingClientRect();
        return header.getAttribute('aria-description').includes('Primary topic type')
          && badge.left > header.querySelector('.node-kicker').getBoundingClientRect().right
          && badge.right <= header.getBoundingClientRect().right;
      })));
      assert.equal(await page.evaluate(() => window.designReview.view.scene.selected), null);
    }
    assert.equal(await page.$(stepButton('next')), null);
    if (mode === 'low-level') assert.equal(await page.$eval(stepButton('local-capabilities'), node => node.textContent), '2. Local capabilities');

    const [customStep, recommended, primary] = steps[1];
    await page.click(stepButton(customStep));
    await page.focus(`[data-facet-kind="${runtime}"]`); await page.keyboard.press('Space');
    assert.equal(await page.evaluate(() => document.activeElement.dataset.facetKind), runtime);
    assert(await page.$('[data-map-focus="Reset this step"]:enabled'));
    const subject = await page.evaluate(primary => {
      const { view } = window.designReview;
      return [...view.designSelection.facets].find(id => view.scene.nodes[id].facet_kind === primary);
    }, primary);
    await page.$eval(`#selectedConnectionsCanvas [data-facet-header="${subject}"]`, node => node.focus());
    await page.keyboard.press('Enter');
    await page.waitForSelector('.map-inspector article');
    await page.click(`[aria-label="Zoom in ${mode === 'high-level' ? 'High-level' : 'Low-level'} design"]`);
    await settle(page);
    const saved = await page.evaluate(() => {
      const { scene } = window.designReview.view;
      return { selected: scene.selected, box: scene.designViewBox };
    });
    const [last, , lastPrimary] = steps.at(-1);
    await page.click(stepButton(last));
    await page.click(`[data-facet-kind="${lastPrimary}"]`);
    assert.equal(await page.$('.map-reading-primary'), null);
    assert.match(await page.$eval('.map-reading-guidance', node => node.textContent), /primary kind for this step is hidden/);
    assert(await page.$('.map-reading-kind-marker'));
    await page.click('[data-map-focus="Reset this step"]');
    assert(await page.$('.map-reading-primary'));
    await page.click(stepButton(customStep)); await settle(page);
    assert.deepEqual(await kinds(page), [...recommended, runtime].sort());
    assert.deepEqual(await page.evaluate(() => {
      const { scene } = window.designReview.view;
      return { selected: scene.selected, box: scene.designViewBox };
    }), saved);
    await page.evaluate(() => {
      const state = window.designReview; state.view.persistence.flush();
      state.view = state.renderSystemMap(state.root, state.payload, state.services);
    });
    assert.equal(await page.$eval('.ca-system-map', root => root.dataset.readingStep), customStep);
    assert.deepEqual(await kinds(page), [...recommended, runtime].sort());
    assert.equal(await page.evaluate(() => window.designReview.view.scene.selected.id), subject);
    await page.click('[data-map-focus="Reset this step"]');
    assert.deepEqual(await kinds(page), [...recommended].sort());
    assert.equal(await page.$('#selectedConnectionsCanvas .map-aspect'), null);
    await page.screenshot({ path: screenshot.replace('.png', `-${mode}-steps.png`), fullPage: true });
    await page.setViewport({ width: 390, height: 844 });
    for (const [id] of steps) {
      await page.click(stepButton(id));
      await page.waitForFunction(() => document.documentElement.scrollWidth <= window.innerWidth);
      assert(await page.$$eval('.map-reading-steps button', buttons => buttons.every(button => {
        const box = button.getBoundingClientRect();
        return box.left >= 0 && box.right <= innerWidth && box.width > 0;
      })));
    }
    await page.screenshot({ path: screenshot.replace('.png', `-${mode}-steps-mobile.png`), fullPage: true });
    await page.setViewport({ width: 1600, height: 1000 });
    await page.click(stepButton(steps[1][0]));
    await page.focus(stepButton(steps[0][0])); await page.keyboard.press('Enter');
    assert.equal(await page.evaluate(() => document.activeElement.dataset.mapFocus), `reading-step:${steps[0][0]}`);
  }
}

export async function checkDomainSteps(page, screenshot) {
  const purpose = 'domain:purpose-and-scope', concepts = 'domain:domain-concepts';
  const participants = 'domain:domain-participants', capability = 'domain:required-capabilities';
  const intentions = 'domain:intentions', rules = 'domain:domain-rules';
  const steps = [
    ['purpose', [purpose]], ['concepts', [purpose, concepts]],
    ['participants', [purpose, concepts, participants]], ['capabilities', [purpose, participants, capability]],
    ['intentions', [purpose, participants, intentions]], ['rules', [purpose, participants, intentions, rules]],
  ];
  assert.deepEqual(await kinds(page), [purpose]);
  const reset = '[data-map-focus="Reset this step"]';
  for (const width of [1160, 800, 1600]) {
    await page.setViewport({ width, height: 1000 }); await settle(page);
    assert(await page.$eval(reset, button => button.disabled && button.getBoundingClientRect().width > 0), 'Resizing a fresh fitted step keeps Reset disabled');
  }
  await page.click('[aria-label="Zoom in Domain"]');
  assert.equal(await page.$eval(reset, button => button.disabled), false);
  await page.click(reset); await settle(page);
  assert(await page.$eval(reset, button => button.disabled));
  assert.equal(await page.$(stepButton('previous')), null);
  await page.waitForSelector('.map-inspector article');
  assert(await page.$eval('.map-reading-primary.selected > rect', rect => {
    const style = getComputedStyle(rect);
    return style.stroke !== getComputedStyle(rect.parentNode.querySelector('.map-reading-primary-strip')).stroke
      && parseFloat(style.strokeWidth) >= 4;
  }), 'The selected Domain purpose has a strong outline independent of its area color');
  assert.equal(await page.evaluate(() => {
    const { scene } = window.designReview.view;
    return scene.nodes[scene.selected.id].facet_kind;
  }), purpose);
  await page.screenshot({ path: screenshot.replace('.png', '-domain-purpose.png'), fullPage: true });
  for (const [index, [step, expected]] of steps.entries()) {
    if (index) {
      await page.focus(stepButton(step));
      await page.keyboard.press('Enter');
    }
    assert.equal(await page.$eval('.ca-system-map', root => root.dataset.readingStep), step);
    assert.deepEqual(await kinds(page), expected.sort());
    assert.equal(await page.$$eval('.map-design-kinds input[data-facet-kind]', nodes => nodes.length), 6);
    assert.equal(await page.$eval(stepButton(step), node => node.getAttribute('aria-current')), 'step');
    assert.equal(await page.$('.map-reading-selection'), null);
    const primary = { purpose, concepts, participants, capabilities: capability, intentions, rules }[step];
    assert.deepEqual(await page.$$eval('.map-reading-primary', nodes => nodes.map(node =>
      window.designReview.view.scene.nodes[node.dataset.facetId].facet_kind)), [primary]);
    assert.deepEqual(await page.$$eval('.map-reading-kind-marker', nodes => nodes.map(node =>
      node.closest('label').querySelector('input').dataset.facetKind)), [primary]);
    assert(await page.$eval('.map-reading-primary-label', marker => {
      const header = marker.closest('[data-facet-header]');
      const badge = marker.getBoundingClientRect(), kind = header.querySelector('.node-kicker').getBoundingClientRect();
      const card = header.getBoundingClientRect();
      return header.getAttribute('aria-description').includes('Primary topic type')
        && badge.left > kind.right && badge.right <= card.right;
    }), 'The primary label is accessible and fits beside the kind within its card');
    if (index) assert.equal(await page.evaluate(() => window.designReview.view.scene.selected), null);
  }
  assert.equal(await page.$(stepButton('next')), null);
  assert.equal(await page.evaluate(() => document.activeElement.dataset.mapFocus), 'reading-step:rules');

  // Inspection and custom filters cannot promote a supporting kind to primary.
  await page.click(stepButton('intentions'));
  await page.$eval('#selectedConnectionsCanvas [aria-label="Inspect topic: Requester"]', node => node.focus());
  await page.keyboard.press('Enter');
  assert.equal(await page.$('.map-reading-primary.selected'), null);
  assert.equal(await page.$eval('.map-reading-primary-strip', node => getComputedStyle(node).stroke), 'rgb(121, 83, 165)');
  await page.$eval('#selectedConnectionsCanvas [aria-label="Inspect topic: I want the original destination preserved"]', node => node.focus());
  await page.keyboard.press('Enter');
  assert(await page.$('.map-reading-primary.selected'));
  assert.equal(await page.$eval('.map-reading-primary.selected > rect', node => getComputedStyle(node).stroke), 'rgb(23, 33, 43)');
  assert.equal(await page.$eval('.map-reading-primary-strip', node => getComputedStyle(node).stroke), 'rgb(121, 83, 165)');
  await page.click(`[data-facet-kind="${intentions}"]`);
  assert.equal(await page.$('.map-reading-primary'), null);
  assert.match(await page.$eval('.map-reading-guidance', node => node.textContent), /primary kind for this step is hidden/);
  assert(await page.$('.map-reading-kind-marker'));
  await page.click('[data-map-focus="Reset this step"]');
  assert(await page.$('.map-reading-primary'));
  assert.equal(await page.$('.map-reading-guidance'), null);

  // Customize a non-current kind using the keyboard, then retain subject,
  // and camera when returning from another question.
  await page.click(stepButton('concepts'));
  await page.focus(`[data-facet-kind="${rules}"]`); await page.keyboard.press('Space');
  assert(await page.$('[data-map-focus="Reset this step"]:enabled'));
  assert.equal(await page.evaluate(() => document.activeElement.dataset.facetKind), rules);
  await page.$eval('#selectedConnectionsCanvas [aria-label="Inspect topic: Dispatch request"]', node => node.focus());
  await page.keyboard.press('Enter');
  await page.click('[aria-label="Zoom in Domain"]');
  await settle(page);
  const saved = await page.evaluate(() => {
    const { scene } = window.designReview.view;
    return { selected: scene.selected, box: scene.designViewBox };
  });
  await page.click(stepButton('rules'));
  await page.click(`[data-facet-kind="${participants}"]`);
  await page.click('[data-map-focus="Reset this step"]');
  assert.deepEqual(await kinds(page), [purpose, participants, intentions, rules].sort());
  assert.equal(await page.$eval('.ca-system-map', root => root.dataset.readingStep), 'rules');
  await page.click(stepButton('concepts')); await settle(page);
  assert.deepEqual(await kinds(page), [purpose, concepts, rules].sort());
  const restored = await page.evaluate(() => {
    const { scene } = window.designReview.view;
    return { selected: scene.selected, box: scene.designViewBox };
  });
  assert.deepEqual(restored, saved);
  await page.click('[data-map-focus="design:high-level"]');
  assert(await page.$('[aria-label="High-level design reading steps"]'));
  assert(await page.$('.map-reading-primary'));
  assert.equal(await page.$eval('.map-reading-kind-marker', node => node.closest('label').querySelector('input').dataset.facetKind),
    'architecture:system-context');
  await page.click('[data-map-focus="design:domain"]');
  assert.deepEqual(await kinds(page), [purpose, concepts, rules].sort());
  assert.equal(await page.$eval('.ca-system-map', root => root.dataset.readingStep), 'concepts');

  // Recreate the view through the ordinary saved-state path. Actual HTTP reload
  // and article-return cases are also exercised by the guided navigation suite.
  await page.evaluate(() => {
    const state = window.designReview;
    state.view.persistence.flush();
    state.view = state.renderSystemMap(state.root, state.payload, state.services);
  });
  assert.deepEqual(await kinds(page), [purpose, concepts, rules].sort());
  await page.click(stepButton('capabilities'));
  assert.deepEqual(await kinds(page), [purpose, participants, capability].sort());
  await page.screenshot({ path: screenshot.replace('.png', '-domain-capabilities.png'), fullPage: true });
  await page.click(stepButton('concepts'));
  await page.click('[data-map-focus="Reset this step"]');
  assert.deepEqual(await kinds(page), [purpose, concepts].sort());
  assert.equal(await page.$('#selectedConnectionsCanvas .map-aspect'), null);

  await page.setViewport({ width: 390, height: 844 });
  for (const [step] of steps) {
    await page.click(stepButton(step));
    await page.waitForFunction(() => document.documentElement.scrollWidth <= window.innerWidth);
    assert(await page.$$eval('.map-reading-steps button', buttons => buttons.every(button => {
      const box = button.getBoundingClientRect();
      return box.left >= 0 && box.right <= innerWidth && box.width > 0;
    })));
  }
  await page.screenshot({ path: screenshot.replace('.png', '-domain-steps-mobile.png'), fullPage: true });
  await page.setViewport({ width: 1600, height: 1000 });
  await page.click(stepButton('concepts'));
  await page.focus(stepButton(steps[0][0])); await page.keyboard.press('Enter');
  assert.equal(await page.evaluate(() => document.activeElement.dataset.mapFocus), 'reading-step:purpose');

  // Leave a customized, fully visible Domain for the existing relationship and
  // palette checks, which deliberately exercise all kinds together.
  const hidden = await page.$$eval('.map-design-kinds input[data-facet-kind]:not(:checked)', nodes => nodes.map(node => node.dataset.facetKind));
  for (const kind of hidden) await page.click(`[data-facet-kind="${kind}"]`);
  await page.$eval('#selectedConnectionsCanvas', node => node.focus()); await page.keyboard.press('Escape');
  await page.click('[data-map-focus="design:high-level"]');
  await page.click('[data-map-focus="design:domain"]');
  assert.equal(await page.evaluate(() => window.designReview.view.scene.selected), null,
    'Returning to Purpose preserves an explicitly cleared inspection');
}
