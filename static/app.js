const REFRESH_SCORES = 30000;      // every 30 seconds
const REFRESH_STANDINGS = 300000;  // every 5 minutes

const escapeHtml = (text) => String(text ?? '').replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

// Team logo, falling back to the abbreviation if the image does not load
const logo = (team) => `
  <span class="logo">${escapeHtml(team.abbreviation)}${team.logo
    ? `<img src="${escapeHtml(team.logo)}" alt="" loading="lazy" onload="this.parentNode.classList.add('has-logo')" onerror="this.remove()">`
    : ''}</span>`;

function side(team, state) {
  const lost = state === 'post' && !team.winner;
  return `
    <div class="side${lost ? ' lost' : ''}">
      ${logo(team)}
      <span class="name">${escapeHtml(team.name)}<small>${escapeHtml(team.record)}</small></span>
      <span class="score">${state === 'pre' ? '' : escapeHtml(team.score)}</span>
    </div>`;
}

function gameCard(game) {
  const start = new Date(game.date);
  const day = start.toLocaleDateString([], { weekday: 'short', month: 'short', day: 'numeric' });
  const time = start.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
  const status = game.state === 'pre' ? time : game.status;
  return `
    <article class="game ${game.state === 'in' ? 'live' : ''}">
      <p class="status"><span>${game.state === 'in' ? '<b>Live</b> ' : ''}${escapeHtml(status)}</span><span>${day}</span></p>
      ${side(game.away, game.state)}
      ${side(game.home, game.state)}
    </article>`;
}

const group = (title, games) => games.length
  ? `<h2>${title}</h2><div class="grid">${games.map(gameCard).join('')}</div>` : '';

async function load(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path} returned ${response.status}`);
  return response.json();
}

async function loadGames() {
  const box = document.getElementById('games');
  try {
    const data = await load('/scoreboard');
    box.innerHTML = (group("Today's games", data.today) || "<h2>Today's games</h2><p class=\"note\">No games scheduled today.</p>")
      + group('Recent results', data.recent) + group('Next up', data.next);
    box.dataset.loaded = 'yes';
    document.getElementById('updated').textContent =
      `Updated ${new Date(data.updated).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}`;
  } catch (error) {
    console.error(error);
    // Keep the last scores on screen if only this refresh failed
    if (!box.dataset.loaded) box.innerHTML = '<p class="note">Scores are unavailable right now. Trying again shortly.</p>';
  }
}

async function loadStandings() {
  const box = document.getElementById('standings');
  try {
    const data = await load('/standings');
    box.innerHTML = `<h2>${escapeHtml(data.season)} standings</h2><div class="tables">` + data.conferences.map((conference) => `
      <table>
        <caption>${escapeHtml(conference.name)}</caption>
        <thead><tr><th scope="col">#</th><th scope="col">Team</th><th scope="col">W</th><th scope="col">L</th><th scope="col" class="wide">Pct</th><th scope="col">GB</th><th scope="col" class="wide">Streak</th></tr></thead>
        <tbody>${conference.teams.map((team, i) => `
          <tr${i === 6 || i === 10 ? ' class="cut"' : ''}>
            <td>${i + 1}</td><th scope="row">${logo(team)}${escapeHtml(team.team)}</th>
            <td>${escapeHtml(team.wins)}</td><td>${escapeHtml(team.losses)}</td><td class="wide">${escapeHtml(team.pct)}</td>
            <td>${escapeHtml(team.gb)}</td><td class="wide">${escapeHtml(team.streak)}</td>
          </tr>`).join('')}</tbody>
      </table>`).join('') + '</div><p class="note">Lines mark the top six, who go straight to the playoffs, and the play-in spots, seeds 7 to 10.</p>';
    box.dataset.loaded = 'yes';
  } catch (error) {
    console.error(error);
    if (!box.dataset.loaded) box.innerHTML = '<p class="note">Standings are unavailable right now. Trying again shortly.</p>';
  }
}

// Tabs: click, or use the left and right arrow keys
const tabs = [...document.querySelectorAll('.tab')];
function showTab(tab) {
  tabs.forEach((t) => {
    const on = t === tab;
    t.setAttribute('aria-selected', on);
    t.tabIndex = on ? 0 : -1;
    document.getElementById(t.getAttribute('aria-controls')).hidden = !on;
  });
}
tabs.forEach((tab, i) => {
  tab.addEventListener('click', () => showTab(tab));
  tab.addEventListener('keydown', (event) => {
    if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
    const next = tabs[(i + 1) % tabs.length];
    showTab(next);
    next.focus();
  });
});

loadGames();
loadStandings();
// Skip refreshes while the page is in a background tab, then catch up on return
setInterval(() => { if (!document.hidden) loadGames(); }, REFRESH_SCORES);
setInterval(() => { if (!document.hidden) loadStandings(); }, REFRESH_STANDINGS);
document.addEventListener('visibilitychange', () => { if (!document.hidden) loadGames(); });
