(() => {
  const section = document.getElementById('avaliacoes');
  if (!section) return;

  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text) node.textContent = text;
    return node;
  };
  const stars = n => '★'.repeat(Math.round(n)) + '☆'.repeat(5 - Math.round(n));

  async function load() {
    try {
      const res = await fetch('/api/avaliacoes');
      if (!res.ok) return;
      const data = await res.json();
      if (!data.reviews.length) return;

      const summary = section.querySelector('.reviews-summary');
      summary.textContent = `${stars(data.nota)} ${data.nota.toFixed(1).replace('.', ',')} · ${data.total} avaliações`;
      summary.hidden = false;
      section.querySelector('.reviews-source').hidden = false;

      section.querySelector('.reviews-grid').append(...data.reviews.map(r => {
        const card = el('article', 'review-card');
        const author = el('a', 'review-author');
        author.href = r.perfil || '#';
        author.target = '_blank';
        author.rel = 'noopener';
        if (r.foto) {
          const img = el('img');
          img.src = r.foto;
          img.alt = '';
          img.referrerPolicy = 'no-referrer';
          author.append(img);
        }
        author.append(el('strong', '', r.nome));
        const rating = el('div', 'review-stars', stars(r.nota));
        rating.setAttribute('aria-label', `${r.nota} de 5 estrelas`);
        card.append(author, rating, el('p', '', r.texto), el('small', '', r.quando));
        return card;
      }));
    } catch { /* sem rede: ficam só os links para o Google */ }
  }

  // Só consulta a API quando a pessoa chega perto da seção (economiza cota).
  new IntersectionObserver(([entry], observer) => {
    if (!entry.isIntersecting) return;
    observer.disconnect();
    load();
  }, { rootMargin: '300px' }).observe(section);
})();
