import { classer, heureConnue, maintenantParis, plusJours } from "./dates.js";

const REGION = "ile-de-france";
const INCONNU = "non renseigné";
const $ = (id) => document.getElementById(id);

const h = (t) => String(t).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const majuscule = (t) => t[0].toUpperCase() + t.slice(1);
const formatDate = (jour, options) => new Date(`${jour.slice(0, 10)}T12:00Z`).toLocaleDateString("fr-FR", { timeZone: "UTC", ...options }).replace(/\b1 (?=\p{L})/u, "1er ");
const dateLongue = (jour) => formatDate(jour, { weekday: "long", day: "numeric", month: "long" });
const dateCourte = (jour) => formatDate(jour, { day: "numeric", month: "short" });
const dateAnnee = (jour) => formatDate(jour, { day: "numeric", month: "long", year: "numeric" });
const heure = (date) => date.slice(11).replace(":", " h ").replace(/ 00$/, "").replace(/^0/, "");

let activites = [];
let sources = [];
let parId = new Map();
let parLieu = new Map();
let groupes;
let carte;

const lieu = (a) => [a.lieu, a.ville].filter(Boolean).join(", ") || `Lieu ${INCONNU}`;
const prix = (a) => (a.prix ? majuscule(a.prix) : `Prix ${INCONNU}`);
const cleLieu = (a) => `${a.lat},${a.lon}`;

function heureDebut([debut, fin]) {
  return debut < maintenantParis() ? `jusqu’à ${heure(fin)}` : heure(debut);
}

function ligne({ activite: a, seance }, quand) {
  const repere = quand ?? (seance && heureConnue(seance) ? heureDebut(seance) : `Horaire ${INCONNU}`);
  return `<li><a class="ligne" href="#fiche/${h(a.id)}">
    <span class="quand${/\d/.test(repere) ? "" : " inconnu"}">${h(repere)}</span>
    <span class="quoi"><strong>${h(a.titre)}</strong><span>${h(lieu(a))}</span>
    <span class="prix${a.prix === "gratuit" ? " gratuit" : ""}">${h(prix(a))}</span></span></a></li>`;
}

// Chaque section n'est dessinée qu'à son ouverture : 3 000 lignes d'un coup ralentiraient le téléphone.
function section(titre, entrees, quand, ouverte = false) {
  const bloc = document.createElement("details");
  bloc.innerHTML = `<summary><h2>${h(titre)}</h2><span>${entrees.length}<span class="cache"> activité${entrees.length > 1 ? "s" : ""}</span></span></summary>`;
  const remplir = () => {
    if (bloc.open && !bloc.querySelector("ul")) {
      bloc.insertAdjacentHTML("beforeend", entrees.length
        ? `<ul>${entrees.map((e) => ligne(e, quand?.(e))).join("")}</ul>`
        : "<ul></ul><p class=\"vide\">Rien de prévu dans nos sources ce jour-là. Regardez les jours suivants.</p>");
    }
  };
  bloc.addEventListener("toggle", remplir);
  bloc.open = ouverte;
  remplir();
  return bloc;
}

function afficherListe(maintenant) {
  const { jours, enCours, plusTard } = groupes;
  const aujourdhui = maintenant.slice(0, 10);
  const nom = (jour) => (jour === aujourdhui ? "Aujourd’hui" : jour === plusJours(aujourdhui, 1) ? "Demain" : majuscule(dateLongue(jour)));
  const sections = jours.map(({ jour, entrees }, i) => section(nom(jour), entrees, null, i === 0));
  sections.push(section("En ce moment, horaires à vérifier", enCours, (e) => `jusqu’au ${dateCourte(e.activite.fin)}`));
  for (const [mois, entrees] of Map.groupBy(plusTard, (e) => e.debut.slice(0, 7))) {
    const titre = majuscule(formatDate(`${mois}-01`, { month: "long", year: "numeric" }));
    sections.push(section(jours.some((j) => j.jour.startsWith(mois)) ? `Suite de ${titre.toLowerCase()}` : titre, entrees, (e) => dateCourte(e.debut)));
  }
  $("liste").replaceChildren(...sections);
}

function creerCarte() {
  const { sud, nord, ouest, est } = groupes.region.limites;
  const aujourdhui = new Set(groupes.jours[0].entrees.map((e) => e.activite.id));
  carte = L.map("carte", { preferCanvas: true, maxBounds: [[sud - 1, ouest - 1], [nord + 1, est + 1]], minZoom: 8 });
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '© les contributeurs d’<a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  }).addTo(carte);
  carte.setView([48.8566, 2.3522], 12);
  const points = [...parLieu].map(([cle, liste]) => ({ cle, liste, jour: liste.some((a) => aujourdhui.has(a.id)) }));
  points.sort((a, b) => a.jour - b.jour); // aujourd'hui par-dessus
  for (const { cle, liste, jour } of points) {
    L.circleMarker(cle.split(",").map(Number), {
      radius: Math.min(7 + Math.sqrt(liste.length), 15), weight: 2, fillOpacity: 0.9,
      color: jour ? "#12306e" : "#ffffff", fillColor: jour ? "#ffc933" : "#1b4aa0",
    }).on("click", () => { location.hash = liste.length === 1 ? `fiche/${liste[0].id}` : `lieu/${cle}`; }).addTo(carte);
  }
}

function montrer(vue) {
  const surCarte = vue === "carte";
  document.body.classList.toggle("sur-carte", surCarte);
  $("vue-carte").hidden = !surCarte;
  $("liste").hidden = $("sources").hidden = surCarte;
  $("voir-carte").setAttribute("aria-pressed", surCarte);
  $("voir-liste").setAttribute("aria-pressed", !surCarte);
  if (surCarte && !carte) creerCarte();
}

const champ = (nom, valeur) => `<div><dt>${nom}</dt><dd${valeur ? "" : ' class="inconnu"'}>${valeur || INCONNU}</dd></div>`;
const lienExterne = (url, texte, classe = "") => `<a class="${classe}" href="${h(url)}" target="_blank" rel="noopener">${texte}</a>`;

function horaires(a, maintenant) {
  const seances = a.seances.filter((s) => s[1] >= maintenant && heureConnue(s));
  if (!seances.length) return null;
  const lignes = seances.slice(0, 5).map(([debut, fin]) => `<li>${h(majuscule(dateLongue(debut)))}, ${heure(debut)}${fin > debut ? ` à ${heure(fin)}` : ""}</li>`);
  return `<ul>${lignes.join("")}</ul>${seances.length > 5 ? "D’autres séances suivent." : ""}`;
}

function contenuFiche(a) {
  const source = sources.find((s) => s.id === a.source);
  const memeJour = a.debut.slice(0, 10) === a.fin.slice(0, 10);
  const dates = memeJour ? `Le ${dateAnnee(a.debut)}` : `Du ${dateAnnee(a.debut)} au ${dateAnnee(a.fin)}`;
  const adresse = [a.lieu, a.adresse, [a.cp, a.ville].filter(Boolean).join(" ")].filter(Boolean).map(h).join("<br>");
  const officiel = a.lien ?? a.lien_source;
  return `<h2 id="fiche-titre">${h(a.titre)}</h2>
    <p class="description">${a.description ? h(a.description) : `Description ${INCONNU}e`}</p>
    <dl>
      ${champ("Dates", h(dates))}
      ${champ("Horaires", horaires(a, maintenantParis()))}
      ${champ("Prix", a.prix && [h(majuscule(a.prix)), a.prix_detail ? h(a.prix_detail) : a.prix === "gratuit" ? "" : `Tarif ${INCONNU}`].filter(Boolean).join("<br>"))}
      ${champ("Adresse", adresse && adresse + (a.lat === null ? "<br><em>Position imprécise : absente de la carte.</em>" : ""))}
      ${champ("Public", a.public && h(a.public))}
      ${champ("Thèmes", a.tags.length && h(a.tags.join(", ")))}
    </dl>
    ${officiel ? lienExterne(officiel, "Ouvrir le site officiel", "action") : ""}
    <p class="source">Source : ${lienExterne(a.lien_source ?? source.page, h(source.nom))}. Vérifiez les informations avant de vous déplacer.</p>`;
}

function contenuLieu(liste) {
  const triees = [...liste].sort((a, b) => prochaine(a).localeCompare(prochaine(b)));
  return `<h2 id="fiche-titre">${h(lieu(liste[0]))}</h2><p>${liste.length} activités à cette adresse</p>
    <ul>${triees.map((a) => ligne({ activite: a }, enCoursSansHoraire(a) ? `jusqu’au ${dateCourte(a.fin)}` : dateCourte(prochaine(a)))).join("")}</ul>`;
}
const prochaine = (a) => a.seances.find((s) => s[1] >= maintenantParis())?.[0] ?? a.debut;
const enCoursSansHoraire = (a) => !a.seances.length && a.debut <= maintenantParis();

// L'adresse (#fiche/… ou #lieu/…) décide de ce qui est ouvert : le bouton retour du téléphone marche donc.
function suivreAdresse() {
  const [type, cle] = decodeURIComponent(location.hash.slice(1)).split("/");
  const activite = type === "fiche" && parId.get(cle);
  const liste = type === "lieu" && parLieu.get(cle);
  if (!activite && !liste) return $("fiche").close();
  $("fiche-contenu").innerHTML = activite ? contenuFiche(activite) : contenuLieu(liste);
  if (!$("fiche").open) $("fiche").showModal();
  $("fiche").scrollTop = 0;
}

function afficherSources() {
  $("sources").innerHTML = `<h2>D’où viennent les activités</h2><ul>${sources.map((s) =>
    `<li>${lienExterne(s.page, h(s.nom))}, licence ${lienExterne(s.licence_url, h(s.licence))}. Import : ${s.maj ? h(`${dateAnnee(s.maj)} à ${heure(s.maj)}`) : INCONNU}.</li>`).join("")}</ul>
    <p>Les données ont été triées et nettoyées. <a href="donnees/${REGION}.json">Télécharger les données</a> (licence ODbL).</p>`;
}

async function demarrer() {
  const reponse = await fetch(`donnees/${REGION}.json`);
  if (!reponse.ok) throw new Error(`HTTP ${reponse.status}`);
  const donnees = await reponse.json();
  const maintenant = maintenantParis();
  sources = donnees.sources;
  activites = donnees.activites.filter((a) => a.fin >= maintenant);
  parId = new Map(activites.map((a) => [a.id, a]));
  parLieu = Map.groupBy(activites.filter((a) => a.lat !== null), cleLieu);
  groupes = { ...classer(activites, maintenant), region: donnees.region };
  $("etat").textContent = `${activites.length.toLocaleString("fr-FR")} activités en ${donnees.region.nom}`;
  afficherListe(maintenant);
  afficherSources();
  suivreAdresse();
}

$("voir-liste").onclick = () => montrer("liste");
$("voir-carte").onclick = () => groupes && montrer("carte");
$("fermer").onclick = () => $("fiche").close();
$("fiche").onclick = (e) => { if (e.target === $("fiche")) $("fiche").close(); };
$("fiche").onclose = () => { if (location.hash) history.pushState(null, "", location.pathname + location.search); };
addEventListener("hashchange", suivreAdresse);
addEventListener("popstate", suivreAdresse);

demarrer().catch((erreur) => {
  console.error(erreur);
  $("etat").textContent = "Les activités n’ont pas pu être chargées. Vérifiez votre connexion, puis rechargez la page.";
});
