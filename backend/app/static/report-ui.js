/* Shared, text-only rendering of review history and evidence export links. */
function reportLinks(activity) {
  const links = document.createElement('p'); links.className = 'report-actions';
  for (const format of ['csv','pdf']) {
    const link = document.createElement('a'); link.href = `/activities/${activity.id}/export.${format}`;
    link.textContent = `Download ${format.toUpperCase()}`; links.append(link);
  }
  return links;
}
function reportTimeline(activity) {
  const details = document.createElement('details'); details.className = 'report-timeline';
  const summary = document.createElement('summary'); summary.textContent = 'Review, correction and resolution history'; details.append(summary);
  for (const [text, id] of [['Corrects report',activity.correction_of],['Newer correction',activity.corrected_by]]) {
    if (!id) continue;
    const note = document.createElement('p'); note.textContent = `${text}: ${id}`; details.append(note);
  }
  if (!activity.history?.length) {
    const note = document.createElement('p'); note.textContent = 'History tracking was introduced after this report. Earlier review actions were not recorded.'; details.append(note);
  }
  const list = document.createElement('ol');
  for (const event of activity.history || []) {
    const item = document.createElement('li'), label = document.createElement('p');
    label.textContent = `${new Date(event.created_at).toLocaleString()} · ${event.actor} · ${event.action.replaceAll('_',' ')} (#${event.revision})`;
    item.append(label);
    const before = event.details.before, after = event.details.after;
    if (after) {
      const text = document.createElement('p'); text.textContent = `${before ? `${before.status} → ` : ''}${after.status}${after.note ? ' · '+after.note : ''}`; item.append(text);
      for (const flag of after.flags || []) {
        const prior = before?.flags?.find(f => f.id === flag.id);
        if (prior && prior.status === flag.status && prior.resolution_note === flag.resolution_note) continue;
        const text = document.createElement('p'); text.textContent = `${flag.source || 'legacy'} flag: ${flag.message} · ${prior ? prior.status+' → ' : ''}${flag.status}${flag.resolution_note ? ' · '+flag.resolution_note : ''}`; item.append(text);
      }
    }
    if (event.details.ai_review) {
      const ai = event.details.ai_review, text = document.createElement('p');
      text.textContent = `AI review (${ai.model}, ${ai.prompt_version}; ${ai.include_photos ? 'including photos' : 'metadata only'}): ${ai.summary} · ${ai.flags_added} suggestions added.`;
      item.append(text);
      if(ai.criteria){const criteria=document.createElement('p');criteria.textContent='AI criteria: '+ai.criteria.checks.join(', ')+(ai.criteria.guidance?' · '+ai.criteria.guidance:'');item.append(criteria);}
    }
    if (event.details.correction_id) { const text=document.createElement('p'); text.textContent='Correction submitted: '+event.details.correction_id; item.append(text); }
    list.append(item);
  }
  details.append(list); return details;
}

function flagEvidenceLinks(flag,activity) {
  const row=document.createElement('p');row.className='report-actions';
  for(const ref of flag.evidence_refs || []) {
    if(ref.startsWith('photo:')){
      const photo=activity.photos.find(p=>p.id===ref.slice(6));if(!photo)continue;
      const link=document.createElement('a');link.href=photo.preview_url||photo.url;link.target='_blank';link.rel='noopener';link.textContent='View flagged '+photo.category.replaceAll('_',' ')+' photo';row.append(link);
    }else if(ref.startsWith('field:')){
      const key=ref.slice(6),text=document.createElement('span');text.textContent='Check '+key.replaceAll('_',' ')+': '+String(activity.data[key] ?? '');row.append(text);
    }
  }
  return row;
}
