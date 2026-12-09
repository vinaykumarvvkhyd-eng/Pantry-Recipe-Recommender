"""Chitti 2.0 - offline, bilingual (English + Telugu) 3D robot chef assistant.

Chitti never calls Gemini or any other API. All knowledge about the website and
about cooking lives in the JavaScript "brain" below, so every answer is
generated instantly inside the browser. The 3D body is drawn with Three.js and
the voice uses the browser's built-in Web Speech API (speech synthesis for
talking, speech recognition for the microphone button).

Usage from app.py::

    from chitti import render_chitti
    render_chitti(context_dict)
"""

from __future__ import annotations

import json
from typing import Any

import streamlit.components.v1 as components

# --------------------------------------------------------------------------- #
# 1. THE BRAIN  (pure JavaScript, no DOM access - runs instantly, fully offline)
# --------------------------------------------------------------------------- #
_BRAIN_JS = r"""
const Brain = (function () {
'use strict';

/* ---------- tiny helpers ---------- */
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const hasTe = s => /[\u0C00-\u0C7F]/.test(s);
const clean = s => String(s || '').replace(/[\u200c\u200d]/g, '').toLowerCase().trim();
const anyIn = (t, arr) => arr.some(k => t.includes(k));
const pick = (L, en, te) => (L === 'te' ? te : en);

/* ---------- ingredient dictionary (English + Telugu) ---------- */
const ING = [
  {id:'chicken', en:'Chicken',  te:'చికెన్',        al:['chicken'], tl:['చికెన్','కోడి మాంసం','కోడి']},
  {id:'egg',     en:'Eggs',     te:'గుడ్లు',         al:['egg'],     tl:['గుడ్డు','గుడ్లు','గుడ్ల','గుడ్డ']},
  {id:'rice',    en:'Rice',     te:'అన్నం / బియ్యం', al:['rice'],    tl:['అన్నం','అన్నము','బియ్యం','బియ్య']},
  {id:'onion',   en:'Onion',    te:'ఉల్లిపాయ',      al:['onion'],   tl:['ఉల్లి']},
  {id:'tomato',  en:'Tomato',   te:'టమాటా',         al:['tomato'],  tl:['టమాట','టమోట','టొమాట','టొమోట']},
  {id:'garlic',  en:'Garlic',   te:'వెల్లుల్లి',     al:['garlic'],  tl:['వెల్లుల్లి']},
  {id:'oil',     en:'Oil',      te:'నూనె',          al:['oil'],     tl:['నూనె','ఆయిల్']},
  {id:'pasta',   en:'Pasta',    te:'పాస్తా',         al:['pasta','macaroni','spaghetti'], tl:['పాస్తా']},
  {id:'potato',  en:'Potato',   te:'బంగాళాదుంప',    al:['potato','aloo'], tl:['బంగాళ','ఆలూ','ఆలుగడ్డ']},
  {id:'cheese',  en:'Cheese',   te:'జున్ను',         al:['cheese'],  tl:['జున్ను','చీజ్']},
  {id:'butter',  en:'Butter',   te:'వెన్న',          al:['butter'],  tl:['వెన్న','బటర్']},
  {id:'milk',    en:'Milk',     te:'పాలు',           al:['milk'],    tl:['పాలు','పాల ']},
  {id:'bread',   en:'Bread',    te:'బ్రెడ్',          al:['bread'],   tl:['బ్రెడ్']},
  {id:'paneer',  en:'Paneer',   te:'పనీర్',          al:['paneer'],  tl:['పనీర్']},
  {id:'curd',    en:'Curd',     te:'పెరుగు',         al:['curd','yogurt','yoghurt'], tl:['పెరుగు']},
  {id:'lemon',   en:'Lemon',    te:'నిమ్మ',          al:['lemon'],   tl:['నిమ్మ']},
  {id:'ginger',  en:'Ginger',   te:'అల్లం',          al:['ginger'],  tl:['అల్లం']},
  {id:'salt',    en:'Salt',     te:'ఉప్పు',          al:['salt'],    tl:['ఉప్పు']}
];
ING.forEach(i => { i.re = new RegExp('(^|[^a-z])(' + i.al.join('|') + ')(s|es)?($|[^a-z])'); });
const ingById = id => ING.find(i => i.id === id);
const ingName = (id, L) => { const i = ingById(id); return i ? pick(L, i.en, i.te) : id; };

function findIng(text) {
  const t = clean(text), out = [];
  ING.forEach(i => { if (i.re.test(t) || i.tl.some(k => t.includes(k))) out.push(i.id); });
  return out;
}
/* Turn a site ingredient label ("Olive Oil", "Chicken Breast") into a known id (or null). */
function idOf(label) { const f = findIng(label); return f.length ? f[0] : null; }

/* ---------- built-in offline recipes (full English + Telugu) ---------- */
const RECIPES = [
 { id:'rice', ing:['rice'], mins:25, kw:['steamed rice','plain rice','cook rice','cooking rice','boil rice','make rice','how to cook rice'], tkw:['అన్నం వండ'],
   name:{en:'Steamed Rice', te:'అన్నం (స్టీమ్డ్ రైస్)'},
   steps:{
    en:['Rinse 1 cup of rice in water 2 to 3 times until the water runs almost clear.',
        'Add the rice to a pot with 2 cups of water and a pinch of salt.',
        'Bring to a boil on high heat, then reduce to low and cover with a lid.',
        'Cook for 15 to 18 minutes without opening the lid.',
        'Switch off the heat, rest for 5 minutes, then fluff with a fork and serve.'],
    te:['ఒక కప్పు బియ్యాన్ని నీళ్ళు దాదాపు తేటగా వచ్చే వరకు 2 లేదా 3 సార్లు కడగండి.',
        'ఒక గిన్నెలో కడిగిన బియ్యం, 2 కప్పుల నీళ్ళు, చిటికెడు ఉప్పు వేయండి.',
        'ఎక్కువ మంట మీద మరిగించి, తర్వాత మంట తగ్గించి మూత పెట్టండి.',
        'మూత తీయకుండా 15 నుండి 18 నిమిషాలు ఉడికించండి.',
        'స్టవ్ ఆపి 5 నిమిషాలు అలాగే ఉంచి, ఫోర్క్‌తో కలిపి వడ్డించండి.']}},
 { id:'eggfriedrice', ing:['rice','egg','onion','garlic','oil'], mins:20, kw:['egg fried rice','fried rice'], tkw:['ఎగ్ ఫ్రైడ్ రైస్','ఫ్రైడ్ రైస్'],
   name:{en:'Egg Fried Rice', te:'ఎగ్ ఫ్రైడ్ రైస్'},
   steps:{
    en:['Cook 1 cup of rice, then spread it on a plate to cool. Cold rice fries better.',
        'Heat 2 tablespoons of oil in a pan. Fry 1 chopped onion and 3 garlic cloves until golden.',
        'Push them to one side, crack in 2 eggs and scramble them quickly.',
        'Add the cooled rice, salt and pepper. Toss on high heat for 3 minutes.',
        'Serve hot.'],
    te:['ఒక కప్పు బియ్యం వండి, ప్లేట్‌లో పరిచి చల్లార్చండి. చల్లటి అన్నం బాగా వేగుతుంది.',
        'పాన్‌లో 2 చెంచాల నూనె వేడి చేసి, తరిగిన ఒక ఉల్లిపాయ, 3 వెల్లుల్లి రెబ్బలు బంగారు రంగు వచ్చే వరకు వేయించండి.',
        'వాటిని ఒక పక్కకు జరిపి, 2 గుడ్లు పగలగొట్టి త్వరగా గిలకొట్టండి.',
        'చల్లారిన అన్నం, ఉప్పు, మిరియాల పొడి వేసి, ఎక్కువ మంట మీద 3 నిమిషాలు కలపండి.',
        'వేడివేడిగా వడ్డించండి.']}},
 { id:'tomatorice', ing:['rice','tomato','onion','garlic','oil'], mins:25, kw:['tomato rice','tomato bath'], tkw:['టమాటా రైస్','టమాటా అన్నం','టొమాటో రైస్','టమోటా రైస్'],
   name:{en:'Tomato Rice', te:'టమాటా రైస్'},
   steps:{
    en:['Cook rice and keep it ready.',
        'Heat 2 tablespoons of oil. Add 1 sliced onion and 2 chopped garlic cloves and fry until soft.',
        'Add 3 chopped tomatoes, half a teaspoon of turmeric, 1 teaspoon of chilli powder and salt. Cook 8 minutes until mushy.',
        'Add the rice and mix gently so the grains do not break. Cook for 2 minutes.',
        'Garnish with coriander and serve.'],
    te:['అన్నం వండి పక్కన పెట్టండి.',
        '2 చెంచాల నూనె వేడి చేసి, ముక్కలు చేసిన ఒక ఉల్లిపాయ, 2 వెల్లుల్లి రెబ్బలు వేసి మెత్తబడే వరకు వేయించండి.',
        '3 తరిగిన టమాటాలు, అర చెంచా పసుపు, ఒక చెంచా కారం, ఉప్పు వేసి, 8 నిమిషాలు మెత్తగా అయ్యే వరకు ఉడికించండి.',
        'అన్నం వేసి, మెతుకులు విరగకుండా మెల్లగా కలిపి 2 నిమిషాలు ఉంచండి.',
        'కొత్తిమీర చల్లి వడ్డించండి.']}},
 { id:'omelette', ing:['egg','onion','tomato','oil'], mins:10, kw:['omelette','omelet','masala omelette'], tkw:['ఆమ్లెట్','ఆమ్లేట్'],
   name:{en:'Masala Omelette', te:'మసాలా ఆమ్లెట్'},
   steps:{
    en:['Finely chop 1 onion and 1 tomato.',
        'Beat 3 eggs with salt, a quarter teaspoon of turmeric and a pinch of chilli powder.',
        'Mix the chopped onion and tomato into the eggs.',
        'Heat a little oil in a pan on medium heat. Pour in the mixture and spread it evenly.',
        'Cook 2 minutes until the bottom sets, flip, cook 1 more minute, and serve.'],
    te:['ఒక ఉల్లిపాయ, ఒక టమాటాను సన్నగా తరగండి.',
        '3 గుడ్లను ఉప్పు, పావు చెంచా పసుపు, చిటికెడు కారంతో గిలకొట్టండి.',
        'అందులో తరిగిన ఉల్లి, టమాటా కలపండి.',
        'పాన్‌లో కొద్దిగా నూనె వేసి మధ్యస్థ మంట మీద మిశ్రమాన్ని సమంగా పోయండి.',
        'అడుగు భాగం ఉడికే వరకు 2 నిమిషాలు ఉంచి, తిరగేసి మరో నిమిషం ఉడికించి వడ్డించండి.']}},
 { id:'scrambled', ing:['egg','butter','milk'], mins:8, kw:['scrambled','scramble'], tkw:['స్క్రాంబుల్డ్','స్క్రాంబుల్'],
   name:{en:'Scrambled Eggs', te:'స్క్రాంబుల్డ్ ఎగ్స్'},
   steps:{
    en:['Whisk 3 eggs with 2 tablespoons of milk and a pinch of salt.',
        'Melt 1 tablespoon of butter in a pan on low heat.',
        'Pour in the eggs and let them sit for 20 seconds.',
        'Gently stir with a spatula, folding as they set, for about 2 minutes.',
        'Remove while still slightly soft. They keep cooking on the plate.'],
    te:['3 గుడ్లను 2 చెంచాల పాలు, చిటికెడు ఉప్పుతో బాగా గిలకొట్టండి.',
        'పాన్‌లో ఒక చెంచా బటర్‌ను తక్కువ మంట మీద కరిగించండి.',
        'గుడ్ల మిశ్రమం పోసి 20 సెకన్లు అలాగే ఉంచండి.',
        'గరిటెతో మెల్లగా కలుపుతూ, సుమారు 2 నిమిషాలు ఉడికించండి.',
        'కొద్దిగా మెత్తగా ఉండగానే దించండి. ప్లేట్‌లో కూడా ఇంకా ఉడుకుతుంది.']}},
 { id:'aloofry', ing:['potato','onion','oil'], mins:30, kw:['aloo fry','potato fry','fried potato'], tkw:['ఆలూ ఫ్రై','బంగాళాదుంప వేపుడు','ఆలూ వేపుడు','ఆలు ఫ్రై'],
   name:{en:'Aloo Fry (Potato Fry)', te:'ఆలూ ఫ్రై (బంగాళాదుంప వేపుడు)'},
   steps:{
    en:['Peel and cut 3 potatoes into small cubes. Chop 1 onion.',
        'Heat 3 tablespoons of oil. Add the potatoes and salt, cover, and cook on medium heat for 10 minutes, stirring now and then.',
        'Add the onion, half a teaspoon of turmeric and 1 teaspoon of chilli powder.',
        'Cook uncovered for 8 minutes until golden and crisp at the edges.',
        'Serve with rice or chapati.'],
    te:['3 బంగాళాదుంపలు తొక్క తీసి చిన్న ముక్కలుగా కోయండి. ఒక ఉల్లిపాయ తరగండి.',
        '3 చెంచాల నూనె వేడి చేసి, బంగాళాదుంప ముక్కలు, ఉప్పు వేసి మూత పెట్టి, మధ్యస్థ మంటపై 10 నిమిషాలు మధ్యమధ్యలో కలుపుతూ ఉడికించండి.',
        'ఉల్లిపాయ, అర చెంచా పసుపు, ఒక చెంచా కారం వేయండి.',
        'మూత తీసి 8 నిమిషాలు, అంచులు కరకరలాడి బంగారు రంగు వచ్చే వరకు వేయించండి.',
        'అన్నం లేదా చపాతీతో వడ్డించండి.']}},
 { id:'chickencurry', ing:['chicken','onion','tomato','garlic','oil'], mins:45, kw:['chicken curry','chicken gravy'], tkw:['చికెన్ కర్రీ','చికెన్ కూర'],
   name:{en:'Chicken Curry', te:'చికెన్ కర్రీ'},
   steps:{
    en:['Wash 500 grams of chicken pieces and marinate with salt, turmeric and chilli powder for 10 minutes.',
        'Heat 3 tablespoons of oil. Fry 2 chopped onions until golden, add 5 chopped garlic cloves and fry for 1 minute.',
        'Add 2 chopped tomatoes and cook until soft and the oil separates.',
        'Add the chicken and cook on high heat for 5 minutes, then pour in 1 cup of water.',
        'Cover and simmer on low heat for 20 minutes, until the chicken is cooked through with no pink inside.',
        'Garnish with coriander and serve with rice.'],
    te:['500 గ్రాముల చికెన్ ముక్కలను కడిగి, ఉప్పు, పసుపు, కారంతో 10 నిమిషాలు మ్యారినేట్ చేయండి.',
        '3 చెంచాల నూనె వేడి చేసి, తరిగిన 2 ఉల్లిపాయలు బంగారు రంగు వచ్చే వరకు వేయించి, 5 వెల్లుల్లి రెబ్బలు వేసి ఒక నిమిషం వేయించండి.',
        '2 తరిగిన టమాటాలు వేసి, మెత్తబడి నూనె పైకి తేలే వరకు ఉడికించండి.',
        'చికెన్ వేసి ఎక్కువ మంట మీద 5 నిమిషాలు వేయించి, ఒక కప్పు నీళ్ళు పోయండి.',
        'మూత పెట్టి, తక్కువ మంట మీద 20 నిమిషాలు, లోపల పింక్ రంగు లేకుండా చికెన్ పూర్తిగా ఉడికే వరకు ఉడికించండి.',
        'కొత్తిమీర చల్లి అన్నంతో వడ్డించండి.']}},
 { id:'garlicpasta', ing:['pasta','garlic','butter','cheese'], mins:20, kw:['garlic butter pasta','garlic pasta','butter pasta','pasta recipe','make pasta','cook pasta'], tkw:['గార్లిక్ పాస్తా','గార్లిక్ బటర్ పాస్తా'],
   name:{en:'Garlic Butter Pasta', te:'గార్లిక్ బటర్ పాస్తా'},
   steps:{
    en:['Boil 200 grams of pasta in salted water for 8 to 10 minutes until al dente. Keep half a cup of the pasta water, then drain.',
        'Melt 2 tablespoons of butter in a pan on low heat.',
        'Add 4 minced garlic cloves and cook for 1 minute without browning.',
        'Add the pasta and a splash of the pasta water. Toss for 1 minute.',
        'Sprinkle grated cheese and black pepper, toss, and serve.'],
    te:['200 గ్రాముల పాస్తాను ఉప్పు నీళ్ళలో 8 నుండి 10 నిమిషాలు ఉడికించి, అర కప్పు పాస్తా నీళ్ళు ఉంచుకుని వడకట్టండి.',
        'పాన్‌లో 2 చెంచాల బటర్ తక్కువ మంట మీద కరిగించండి.',
        '4 సన్నగా తరిగిన వెల్లుల్లి రెబ్బలు వేసి, రంగు మారకుండా ఒక నిమిషం వేయించండి.',
        'పాస్తా, కొద్దిగా పాస్తా నీళ్ళు వేసి ఒక నిమిషం కలపండి.',
        'తురిమిన జున్ను, మిరియాల పొడి చల్లి కలిపి వడ్డించండి.']}},
 { id:'mashed', ing:['potato','butter','milk'], mins:25, kw:['mashed potato','mash potato','mashed'], tkw:['మాష్డ్ పొటాటో','మెత్తని బంగాళాదుంప'],
   name:{en:'Mashed Potatoes', te:'మెత్తని బంగాళాదుంప (మాష్డ్ పొటాటో)'},
   steps:{
    en:['Peel and cut 4 potatoes into chunks.',
        'Boil in salted water for about 15 minutes, until a fork goes in easily. Drain.',
        'Mash well while still hot.',
        'Add 2 tablespoons of butter and a quarter cup of warm milk. Mix until creamy.',
        'Season with salt and pepper and serve.'],
    te:['4 బంగాళాదుంపలు తొక్క తీసి ముక్కలుగా కోయండి.',
        'ఉప్పు నీళ్ళలో సుమారు 15 నిమిషాలు, ఫోర్క్ సులభంగా దిగే వరకు ఉడికించి నీళ్ళు వడకట్టండి.',
        'వేడిగా ఉండగానే బాగా మెదపండి.',
        '2 చెంచాల బటర్, పావు కప్పు వెచ్చని పాలు కలిపి మెత్తగా అయ్యే వరకు కలపండి.',
        'ఉప్పు, మిరియాల పొడి వేసి వడ్డించండి.']}},
 { id:'cheesetoast', ing:['bread','cheese','butter'], mins:8, kw:['cheese toast','toast'], tkw:['చీజ్ టోస్ట్'],
   name:{en:'Cheese Toast', te:'చీజ్ టోస్ట్'},
   steps:{
    en:['Spread butter on 2 bread slices.',
        'Top them with grated cheese.',
        'Toast on a hot pan, cheese side up, covered with a lid for 3 minutes. Or grill in an oven for 4 minutes.',
        'Cook until the cheese melts and the base is crisp.',
        'Cut and serve hot.'],
    te:['2 బ్రెడ్ ముక్కలపై బటర్ రాయండి.',
        'పైన తురిమిన జున్ను చల్లండి.',
        'వేడి పాన్ మీద జున్ను పైకి ఉండేలా పెట్టి, మూత మూసి 3 నిమిషాలు, లేదా ఓవెన్‌లో 4 నిమిషాలు కాల్చండి.',
        'జున్ను కరిగి, అడుగు కరకరలాడే వరకు ఉంచండి.',
        'ముక్కలుగా కోసి వేడిగా వడ్డించండి.']}},
 { id:'bhurji', ing:['paneer','onion','tomato','oil'], mins:15, kw:['paneer bhurji','bhurji'], tkw:['పనీర్ భుర్జీ','భుర్జీ'],
   name:{en:'Paneer Bhurji', te:'పనీర్ భుర్జీ'},
   steps:{
    en:['Crumble 200 grams of paneer with your hands.',
        'Heat 2 tablespoons of oil and fry 1 chopped onion until golden.',
        'Add 1 chopped tomato, half a teaspoon of turmeric, 1 teaspoon of chilli powder and salt. Cook for 4 minutes.',
        'Add the paneer, mix, and cook for 3 minutes.',
        'Garnish with coriander and serve with chapati.'],
    te:['200 గ్రాముల పనీర్‌ను చేతితో పొడిగా చేయండి.',
        '2 చెంచాల నూనె వేడి చేసి, తరిగిన ఒక ఉల్లిపాయ బంగారు రంగు వచ్చే వరకు వేయించండి.',
        'తరిగిన ఒక టమాటా, అర చెంచా పసుపు, ఒక చెంచా కారం, ఉప్పు వేసి 4 నిమిషాలు ఉడికించండి.',
        'పనీర్ వేసి కలిపి 3 నిమిషాలు ఉడికించండి.',
        'కొత్తిమీర చల్లి చపాతీతో వడ్డించండి.']}}
];
const recipeById = id => RECIPES.find(r => r.id === id);

/* ---------- ingredient substitutes (offline, replaces the Gemini substitute) ---------- */
const SUBS = {
 butter:{en:'Use ghee or cooking oil in the same amount.', te:'అదే మోతాదులో నెయ్యి లేదా వంట నూనె వాడండి.'},
 milk:{en:'Use thin curd mixed with water in equal parts, or coconut milk.', te:'సమాన భాగాలుగా పెరుగు, నీళ్ళు కలిపి వాడండి, లేదా కొబ్బరి పాలు వాడండి.'},
 egg:{en:'In curries or batters use a quarter cup of curd or half a mashed banana per egg. For scrambles, use crumbled paneer.', te:'కూరల్లో లేదా పిండిలో ఒక్కో గుడ్డుకు పావు కప్పు పెరుగు లేదా సగం మెత్తని అరటిపండు వాడండి. స్క్రాంబుల్ కోసం పనీర్ పొడి వాడండి.'},
 garlic:{en:'Use half a teaspoon of garlic powder per clove, or a pinch of asafoetida (hing) with a little ginger.', te:'ఒక్కో రెబ్బకు అర చెంచా వెల్లుల్లి పొడి, లేదా చిటికెడు ఇంగువ, కొద్దిగా అల్లం వాడండి.'},
 onion:{en:'Use spring onions, or 1 teaspoon of onion powder per onion, or finely chopped cabbage.', te:'ఉల్లికాడలు, లేదా ఒక్కో ఉల్లికి ఒక చెంచా ఉల్లిపొడి, లేదా సన్నగా తరిగిన క్యాబేజీ వాడండి.'},
 tomato:{en:'Use a little tamarind pulp or lemon juice with a spoon of curd for the tang, or tomato puree.', te:'పులుపు కోసం కొద్దిగా చింతపండు గుజ్జు లేదా నిమ్మరసం, ఒక చెంచా పెరుగు, లేదా టమాటా ప్యూరీ వాడండి.'},
 cheese:{en:'Use grated paneer with a pinch of salt, or a spoon of thick cream.', te:'తురిమిన పనీర్‌లో చిటికెడు ఉప్పు కలిపి, లేదా కొద్దిగా మీగడ వాడండి.'},
 chicken:{en:'Use paneer, soya chunks, mushrooms or boiled chickpeas.', te:'పనీర్, సోయా చంక్స్, పుట్టగొడుగులు లేదా ఉడికించిన శనగలు వాడండి.'},
 rice:{en:'Use broken wheat (dalia), millets like foxtail millet, or quinoa.', te:'గోధుమ రవ్వ, కొర్రలు వంటి చిరుధాన్యాలు లేదా క్వినోవా వాడండి.'},
 pasta:{en:'Use noodles, macaroni or thin vermicelli.', te:'నూడుల్స్, మాకరోని లేదా సేమియా వాడండి.'},
 oil:{en:'Use ghee or any other cooking oil. Olive oil can be swapped with sunflower or groundnut oil.', te:'నెయ్యి లేదా ఏదైనా ఇతర వంట నూనె వాడండి.'},
 potato:{en:'Use sweet potato or raw banana.', te:'చిలగడదుంప లేదా అరటికాయ వాడండి.'},
 bread:{en:'Use chapati or dosa.', te:'చపాతీ లేదా దోశ వాడండి.'},
 paneer:{en:'Use tofu or thick hung curd.', te:'టోఫు లేదా నీళ్ళు తీసిన గట్టి పెరుగు వాడండి.'},
 lemon:{en:'Use tamarind water or a splash of vinegar.', te:'చింతపండు రసం లేదా కొద్దిగా వెనిగర్ వాడండి.'},
 curd:{en:'Use buttermilk, or milk with a few drops of lemon juice.', te:'మజ్జిగ, లేదా పాలలో కొన్ని చుక్కల నిమ్మరసం వాడండి.'},
 ginger:{en:'Use a pinch of dry ginger powder.', te:'చిటికెడు శొంఠి (ఎండు అల్లం) పొడి వాడండి.'},
 salt:{en:'Use black salt or a splash of soy sauce, but go lightly.', te:'నల్ల ఉప్పు లేదా కొద్దిగా సోయా సాస్ వాడండి, కానీ తక్కువగా.'}
};

/* ---------- website knowledge (English + Telugu) ---------- */
const SITE = {
 about:{
  en:'This is the **Pantry Recipe Recommender**, project PY-072 in Smart Home & Utilities. You tell it which ingredients you have at home. It searches the online recipe database TheMealDB, checks every recipe\'s full ingredient list, and ranks recipes by how many of your ingredients they use. Each recipe shows step-by-step instructions, a video link and what is missing, so you can shop. You can also save favourites and plan a whole week of meals.',
  te:'ఇది **పాంట్రీ రెసిపీ రికమెండర్**, స్మార్ట్ హోమ్ & యుటిలిటీస్ విభాగంలో PY-072 ప్రాజెక్ట్. మీ ఇంట్లో ఉన్న పదార్థాలను ఎంచుకుంటే, TheMealDB నుండి వంటకాలను వెతికి, ప్రతి వంటకం పూర్తి పదార్థాల జాబితాను పరిశీలించి, మీ పదార్థాలు ఎక్కువగా సరిపోయే వాటిని ముందు చూపిస్తుంది. ప్రతి వంటకానికి స్టెప్-బై-స్టెప్ విధానం, వీడియో లింక్, లేని పదార్థాల జాబితా ఉంటాయి. ఇష్టమైన వాటిని సేవ్ చేయవచ్చు, వారం మొత్తం భోజన ప్రణాళిక కూడా వేసుకోవచ్చు.'},
 features:{
  en:'Here is everything the website can do:\n1. **Pantry Manager** in the left sidebar: add or remove the ingredients you have.\n2. **Discover Recipes**: searches TheMealDB and ranks recipes by your pantry.\n3. **Recipe Page**: step-by-step method, YouTube video link, matched and missing ingredients, and a downloadable shopping list.\n4. **Favourites**: save recipes and open them any time.\n5. **Weekly Meal Plan**: assign meals to Monday to Sunday, Breakfast, Lunch and Dinner, and get one combined shopping list.\n6. **Login**: every user gets their own pantry, favourites and plan.\n7. **Me, Chitti**: I explain the website and guide you through cooking, in English and Telugu.',
  te:'ఈ వెబ్‌సైట్‌లో ఉన్న సౌకర్యాలు ఇవి:\n1. **ప్యాంట్రీ మేనేజర్** (ఎడమ సైడ్‌బార్): మీ దగ్గర ఉన్న పదార్థాలను జోడించండి, తీసివేయండి.\n2. **డిస్కవర్ రెసిపీస్**: TheMealDB లో వెతికి, మీ ప్యాంట్రీకి సరిపోయే వంటకాలను ర్యాంక్ చేస్తుంది.\n3. **రెసిపీ పేజీ**: స్టెప్-బై-స్టెప్ విధానం, యూట్యూబ్ వీడియో లింక్, ఉన్న మరియు లేని పదార్థాలు, డౌన్‌లోడ్ చేసుకునే షాపింగ్ జాబితా.\n4. **ఫేవరెట్స్**: ఇష్టమైన వంటకాలను సేవ్ చేసి ఎప్పుడైనా తెరవండి.\n5. **వీక్లీ మీల్ ప్లాన్**: సోమవారం నుండి ఆదివారం వరకు, అల్పాహారం, భోజనం, రాత్రి భోజనం కోసం వంటకాలను కేటాయించి, ఒకే కలిపిన షాపింగ్ జాబితా పొందండి.\n6. **లాగిన్**: ప్రతి వినియోగదారుకు సొంత ప్యాంట్రీ, ఫేవరెట్స్, ప్రణాళిక ఉంటాయి.\n7. **నేను, చిట్టి**: వెబ్‌సైట్ గురించి వివరిస్తాను, వంట చేయడంలో ఇంగ్లీష్, తెలుగులో మార్గదర్శనం చేస్తాను.'},
 pantry:{
  en:'Your **Pantry** is in the left sidebar.\n1. Type ingredients separated by commas, or tap a quick staple such as Chicken, Eggs or Rice.\n2. Or click **Load TheMealDB Ingredient List** and pick from the full catalogue.\n3. Each item has a **✕** button to remove it, and **Clear Pantry** empties everything.\nYour pantry is saved to your account, so it is still there next time.',
  te:'మీ **ప్యాంట్రీ** ఎడమ వైపు సైడ్‌బార్‌లో ఉంటుంది.\n1. పదార్థాలను కామాలతో వేరు చేసి టైప్ చేయండి, లేదా చికెన్, గుడ్లు, అన్నం వంటి క్విక్ స్టేపుల్స్‌ను నొక్కండి.\n2. లేదా **Load TheMealDB Ingredient List** నొక్కి, పూర్తి జాబితా నుండి ఎంచుకోండి.\n3. ప్రతి పదార్థం పక్కన **✕** బటన్‌తో తీసివేయవచ్చు, **Clear Pantry** అన్నింటినీ తొలగిస్తుంది.\nమీ ప్యాంట్రీ మీ ఖాతాలో సేవ్ అవుతుంది, కాబట్టి తర్వాత కూడా ఉంటుంది.'},
 discover:{
  en:'To find recipes:\n1. Add ingredients to your pantry.\n2. Open the **Discover Recipes** tab.\n3. Click **Search Online Recipes**. The app searches TheMealDB and checks each recipe\'s full ingredient list.\n4. Results are ranked by how many of your ingredients they use. Each card shows the match and what is missing.\nYou can filter by Vegetarian or Non-Vegetarian and by category. **Load Sample Pantry** fills a quick demo set.',
  te:'వంటకాలను కనుగొనడానికి:\n1. మీ ప్యాంట్రీలో పదార్థాలను జోడించండి.\n2. **Discover Recipes** ట్యాబ్ తెరవండి.\n3. **Search Online Recipes** నొక్కండి. యాప్ TheMealDB లో వెతికి, ప్రతి వంటకం పూర్తి పదార్థాల జాబితాను పరిశీలిస్తుంది.\n4. మీ పదార్థాలు ఎక్కువగా సరిపోయే వంటకాలు ముందు వస్తాయి. ప్రతి కార్డ్‌లో సరిపోయినవి, లేనివి చూపిస్తుంది.\nశాకాహారం లేదా మాంసాహారం, కేటగిరీ ప్రకారం ఫిల్టర్ చేయవచ్చు. **Load Sample Pantry** నమూనా పదార్థాలను నింపుతుంది.'},
 recipepage:{
  en:'Click a recipe card to open the **Recipe Page**. It shows:\n1. A match bar with how many ingredients you already have.\n2. Matched and missing ingredients.\n3. The full step-by-step method.\n4. A YouTube video link and the original source link.\n5. A downloadable **shopping list** for what is missing.\n6. Buttons to save it to **Favourites** or add it to the **Weekly Meal Plan**.\nAsk me to "read this recipe" and I will guide you through it step by step.',
  te:'ఏదైనా రెసిపీ కార్డ్ నొక్కితే **రెసిపీ పేజీ** తెరుచుకుంటుంది. అందులో:\n1. మీ దగ్గర ఎన్ని పదార్థాలు ఉన్నాయో చూపే మ్యాచ్ బార్.\n2. ఉన్న, లేని పదార్థాలు.\n3. పూర్తి స్టెప్-బై-స్టెప్ విధానం.\n4. యూట్యూబ్ వీడియో లింక్, అసలు మూల లింక్.\n5. లేని పదార్థాల కోసం డౌన్‌లోడ్ చేసుకునే **షాపింగ్ జాబితా**.\n6. **ఫేవరెట్స్**‌లో సేవ్ చేయడానికి, **వీక్లీ మీల్ ప్లాన్**‌లో చేర్చడానికి బటన్లు.\n"ఈ రెసిపీ చదువు" అని చెబితే, నేను స్టెప్ బై స్టెప్ చెబుతాను.'},
 favourites:{
  en:'Press **☆ Save to Favourites** on any recipe card or recipe page. Everything you save appears in the **Favourites** tab, and it is stored in your account, so it is there the next time you log in. Press **★ Remove from Favourites** to remove one.',
  te:'ఏ రెసిపీ కార్డ్ లేదా రెసిపీ పేజీలో అయినా **☆ Save to Favourites** నొక్కండి. సేవ్ చేసినవన్నీ **Favourites** ట్యాబ్‌లో కనిపిస్తాయి, అవి మీ ఖాతాలో నిల్వ అవుతాయి కాబట్టి మళ్ళీ లాగిన్ అయినప్పుడు కూడా ఉంటాయి. తీసివేయడానికి **★ Remove from Favourites** నొక్కండి.'},
 mealplan:{
  en:'Open the **Weekly Meal Plan** tab.\n1. Use **Quick Assign** to choose a recipe, a day (Monday to Sunday) and a slot (Breakfast, Lunch or Dinner), then press Assign.\n2. The week grid shows every planned meal and how many of its ingredients you already have.\n3. The site builds **one combined shopping list** for the whole week and leaves out what is already in your pantry. You can download it.\n4. **Clear Week** resets the plan.',
  te:'**Weekly Meal Plan** ట్యాబ్ తెరవండి.\n1. **Quick Assign** లో వంటకం, రోజు (సోమవారం నుండి ఆదివారం), సమయం (అల్పాహారం, భోజనం లేదా రాత్రి భోజనం) ఎంచుకుని Assign నొక్కండి.\n2. వారం గ్రిడ్‌లో ప్రణాళిక వేసిన ప్రతి భోజనం, దాని పదార్థాలు ఎన్ని మీ దగ్గర ఉన్నాయో కనిపిస్తుంది.\n3. వెబ్‌సైట్ వారం మొత్తానికి **ఒకే కలిపిన షాపింగ్ జాబితా** తయారు చేసి, మీ ప్యాంట్రీలో ఉన్నవాటిని తీసేస్తుంది. దాన్ని డౌన్‌లోడ్ చేసుకోవచ్చు.\n4. **Clear Week** ప్రణాళికను రీసెట్ చేస్తుంది.'},
 login:{
  en:'On the login page there are two tabs. **Sign In** takes your username and password. **Create Account** takes a username, display name and a password of at least 6 characters, entered twice. To explore quickly, press **Continue as Chef Demo**, which uses the demo account (username demo, password pantry123). **Sign Out** is in the sidebar.',
  te:'లాగిన్ పేజీలో రెండు ట్యాబ్‌లు ఉన్నాయి. **Sign In** లో యూజర్‌నేమ్, పాస్‌వర్డ్ ఇవ్వండి. **Create Account** లో యూజర్‌నేమ్, డిస్‌ప్లే నేమ్, కనీసం 6 అక్షరాల పాస్‌వర్డ్ రెండు సార్లు ఇవ్వండి. త్వరగా చూడాలంటే **Continue as Chef Demo** నొక్కండి, ఇది డెమో ఖాతా (యూజర్‌నేమ్ demo, పాస్‌వర్డ్ pantry123) వాడుతుంది. **Sign Out** సైడ్‌బార్‌లో ఉంటుంది.'},
 diet:{
  en:'This app never shows beef. Beef ingredients are removed from the ingredient catalogue and any recipe containing beef is filtered out. Recipes are also labelled Vegetarian or Non-Vegetarian, and following common Indian convention, anything with egg, meat, fish or seafood counts as Non-Vegetarian. You can filter by that on the Discover tab.',
  te:'ఈ యాప్ బీఫ్‌ను ఎప్పుడూ చూపించదు. పదార్థాల జాబితా నుండి బీఫ్ తొలగించబడింది, బీఫ్ ఉన్న ఏ వంటకమైనా ఫిల్టర్ అవుతుంది. వంటకాలు శాకాహారం లేదా మాంసాహారం అని లేబుల్ అవుతాయి; భారతీయ పద్ధతి ప్రకారం గుడ్డు, మాంసం, చేపలు, సముద్ర ఆహారం ఉంటే మాంసాహారం. Discover ట్యాబ్‌లో దాని ప్రకారం ఫిల్టర్ చేయవచ్చు.'},
 matching:{
  en:'Here is how matching works. The app finds the main ingredients in your pantry, such as chicken, egg, rice, paneer, pasta or potato. Those must appear in a recipe. Supporting ingredients like onion, garlic, tomato and herbs are optional and only improve the ranking. TheMealDB cannot search many ingredients at once, so the app searches each one, combines the lists, loads every recipe\'s full ingredient list, and ranks locally. Each card shows the true matched count, so a partial match is never shown as a full one.',
  te:'మ్యాచింగ్ ఇలా పనిచేస్తుంది. మీ ప్యాంట్రీలోని ప్రధాన పదార్థాలను (చికెన్, గుడ్డు, అన్నం, పనీర్, పాస్తా, బంగాళాదుంప) యాప్ గుర్తిస్తుంది. అవి వంటకంలో తప్పనిసరిగా ఉండాలి. ఉల్లి, వెల్లుల్లి, టమాటా, ఆకుకూరల వంటి సహాయక పదార్థాలు తప్పనిసరి కాదు, ర్యాంకింగ్ మాత్రమే మెరుగుపరుస్తాయి. TheMealDB ఒకేసారి చాలా పదార్థాలను వెతకలేదు కాబట్టి, యాప్ ఒక్కొక్కటి వెతికి, జాబితాలను కలిపి, ప్రతి వంటకం పూర్తి పదార్థాల జాబితా తెచ్చి, స్థానికంగా ర్యాంక్ చేస్తుంది. ప్రతి కార్డ్‌లో నిజమైన సరిపోలిక సంఖ్య చూపిస్తుంది.'},
 gemini:{
  en:'The sidebar has an optional **Gemini AI Substitutes** box, where you can paste a Gemini key to get AI substitute ideas for missing ingredients. I, Chitti, do not use Gemini or any API. I answer instantly from my own built-in knowledge, so I even work offline. For substitutes, just ask me, for example "substitute for butter".',
  te:'సైడ్‌బార్‌లో ఐచ్ఛికమైన **Gemini AI Substitutes** బాక్స్ ఉంది, అందులో Gemini కీ పెడితే లేని పదార్థాలకు AI సూచనలు వస్తాయి. నేను, చిట్టి, Gemini లేదా ఏ API నీ వాడను. నా సొంత జ్ఞానం నుండి వెంటనే సమాధానం ఇస్తాను, ఇంటర్నెట్ లేకపోయినా పనిచేస్తాను. ప్రత్యామ్నాయాల కోసం నన్నే అడగండి, ఉదాహరణకు "వెన్నకు బదులు ఏమి?"'},
 who:{
  en:'I am **Chitti 2.0**, the robot chef of this website. I know every part of the site, I can tell you what to cook with the ingredients you picked, and I guide you through each recipe step by step. I speak English and Telugu, and I reply in the language you use. I work completely offline, so my answers are instant.',
  te:'నేను **చిట్టి 2.0**, ఈ వెబ్‌సైట్ రోబో చెఫ్‌ని. ఈ సైట్‌లోని ప్రతి భాగం నాకు తెలుసు, మీరు ఎంచుకున్న పదార్థాలతో ఏమి వండవచ్చో చెబుతాను, ప్రతి వంటకాన్ని స్టెప్ బై స్టెప్ వివరిస్తాను. నేను ఇంగ్లీష్, తెలుగు మాట్లాడతాను, మీరు ఏ భాష వాడితే అదే భాషలో సమాధానం ఇస్తాను. నేను పూర్తిగా ఆఫ్‌లైన్‌లో పనిచేస్తాను, కాబట్టి సమాధానాలు వెంటనే వస్తాయి.'}
};
const VIEW_KEY = {'Discover Recipes':'discover', 'Recipe Page':'recipepage', 'Favourites':'favourites', 'Weekly Meal Plan':'mealplan'};

/* ---------- reply builders ---------- */
function R(L, en, te, extra) {
  const txt = pick(L, en, te);
  const out = {html: txt, speak: [{t: txt, l: L}], options: [], emotion: 'normal', lang: L};
  if (extra) Object.assign(out, extra);
  return out;
}
const Rs = (L, key, extra) => R(L, SITE[key].en, SITE[key].te, extra);
const listNames = (ids, L) => ids.map(i => ingName(i, L)).join(', ');

function startRecipe(state, recipe, L, ctx) {
  const pantryIds = ((ctx && ctx.pantry) || []).map(idOf).filter(Boolean);
  state.cook = {kind:'builtin', recipe, idx:0, lang:L, done:false};
  state.options = null;
  const have = recipe.ing.filter(i => pantryIds.includes(i));
  const miss = recipe.ing.filter(i => !pantryIds.includes(i));
  let head;
  if (L === 'te') {
    head = `సరే, **${recipe.name.te}** వండుదాం! (సుమారు ${recipe.mins} నిమిషాలు)\nకావలసిన పదార్థాలు: ${listNames(recipe.ing, L)}, ఉప్పు, నీళ్ళు.`;
    if (pantryIds.length) head += miss.length ? `\nమీ ప్యాంట్రీలో లేనివి: ${listNames(miss, L)}.` : '\nఅన్ని పదార్థాలు మీ దగ్గర ఉన్నాయి!';
  } else {
    head = `Great, let's cook **${recipe.name.en}**! (about ${recipe.mins} minutes)\nYou need: ${listNames(recipe.ing, L)}, plus salt and water.`;
    if (pantryIds.length) head += miss.length ? `\nMissing from your pantry: ${listNames(miss, L)}.` : '\nYou already have every ingredient!';
  }
  const step = stepMessage(state, L, true);
  return {html: head + '\n\n' + step.html, speak: [{t: head, l: L}].concat(step.speak), options: [], emotion: 'happy', lang: L, wave: true};
}

function startSiteRecipe(state, ctx, L) {
  const rc = ctx.recipe;
  state.cook = {kind:'site', recipe:{name: rc.name, steps: rc.steps, ing: rc.ingredients || [], missing: rc.missing || []}, idx:0, lang:L, done:false};
  state.options = null;
  const ingText = (rc.ingredients || []).slice(0, 14).map(i => (i.measure ? i.measure + ' ' : '') + i.name).join(', ');
  let head;
  if (L === 'te') {
    head = `ఈ పేజీలోని **${esc(rc.name)}** రెసిపీని స్టెప్ బై స్టెప్ చెబుతాను.\nపదార్థాలు: ${esc(ingText)}.`;
    if ((rc.missing || []).length) head += `\nమీ ప్యాంట్రీలో లేనివి: ${esc(rc.missing.join(', '))}.`;
    head += '\n(ఈ వంటకం TheMealDB నుండి ఇంగ్లీష్‌లో వచ్చింది, కాబట్టి స్టెప్స్ ఇంగ్లీష్‌లో చదువుతాను. తెలుగు వివరణ కావాలంటే నా సొంత వంటకాలను అడగండి.)';
  } else {
    head = `I'll walk you through **${esc(rc.name)}** from this page, step by step.\nIngredients: ${esc(ingText)}.`;
    if ((rc.missing || []).length) head += `\nMissing from your pantry: ${esc(rc.missing.join(', '))}.`;
  }
  const step = stepMessage(state, L, true);
  return {html: head + '\n\n' + step.html, speak: [{t: head.replace(/\*\*/g, ''), l: L === 'te' ? 'te' : 'en'}].concat(step.speak), options: [], emotion: 'happy', lang: L, wave: true};
}

function stepMessage(state, L, first) {
  const c = state.cook, n = (c.kind === 'builtin') ? c.recipe.steps.en.length : c.recipe.steps.length;
  const i = c.idx;
  let text, tl;
  if (c.kind === 'builtin') { text = c.recipe.steps[L][i]; tl = L; }
  else { text = c.recipe.steps[i]; tl = 'en'; }
  const label = pick(L, `Step ${i + 1} of ${n}`, `స్టెప్ ${i + 1} / ${n}`);
  let html = `**${label}**\n${c.kind === 'site' ? esc(text) : text}`;
  const spoken = [{t: label + '.', l: L}, {t: text, l: tl}];
  let emotion = 'normal';
  if (i === n - 1) {
    const end = pick(L, 'That was the last step. Enjoy your meal!', 'ఇదే చివరి స్టెప్. భోజనం ఆనందించండి!');
    html += '\n\n' + end; spoken.push({t: end, l: L}); emotion = 'happy'; c.done = true;
  } else {
    const hint = pick(L, 'Say "next" when you are ready.', '"తరువాత" అని చెప్పండి, మీరు సిద్ధంగా ఉన్నప్పుడు.');
    html += '\n\n_' + hint + '_'; if (!first) spoken.push({t: hint, l: L});
  }
  return {html, speak: spoken, options: [], emotion, lang: L};
}

function cookCommand(state, cmd, L) {
  const c = state.cook;
  if (!c) return R(L, 'We are not cooking anything yet. Tell me your ingredients, or ask "what can I cook?" and I will suggest dishes.',
                      'ఇంకా ఏదీ వండటం మొదలుపెట్టలేదు. మీ పదార్థాలు చెప్పండి, లేదా "ఏమి వండగలను?" అని అడగండి, నేను వంటకాలు సూచిస్తాను.');
  c.lang = L;
  const n = (c.kind === 'builtin') ? c.recipe.steps.en.length : c.recipe.steps.length;
  if (cmd === 'stop') { state.cook = null; return R(L, 'Okay, I stopped the recipe. Ask me anything else!', 'సరే, రెసిపీని ఆపేశాను. ఇంకేమైనా అడగండి!', {stopSpeech: true}); }
  if (cmd === 'next') {
    if (c.idx >= n - 1) return R(L, 'That was already the last step. Enjoy your meal! Say "start over" to repeat the recipe.', 'ఇదివరకే చివరి స్టెప్ అయింది. భోజనం ఆనందించండి! మళ్ళీ మొదటి నుండి కావాలంటే "మళ్ళీ మొదటి నుండి" అనండి.', {emotion: 'happy'});
    c.idx++;
  }
  if (cmd === 'prev') { if (c.idx === 0) return R(L, 'This is the first step, there is nothing before it.', 'ఇదే మొదటి స్టెప్, దీనికి ముందు ఏదీ లేదు.'); c.idx--; c.done = false; }
  if (cmd === 'restart') { c.idx = 0; c.done = false; }
  if (cmd === 'all') {
    const steps = (c.kind === 'builtin') ? c.recipe.steps[L] : c.recipe.steps;
    const tl = (c.kind === 'builtin') ? L : 'en';
    const html = steps.map((s, i) => `**${i + 1}.** ${c.kind === 'site' ? esc(s) : s}`).join('\n');
    return {html, speak: steps.map((s, i) => ({t: pick(L, 'Step ', 'స్టెప్ ') + (i + 1) + '. ' + s, l: tl})), options: [], emotion: 'normal', lang: L};
  }
  if (cmd.startsWith('goto:')) { c.idx = Math.max(0, Math.min(n - 1, parseInt(cmd.slice(5), 10) - 1)); c.done = false; }
  return stepMessage(state, L, false);
}

function suggestFromIngredients(state, ids, ctx, L, fromPantry) {
  const scored = RECIPES.map(r => {
    const have = r.ing.filter(i => ids.includes(i));
    return {r, have, miss: r.ing.filter(i => !ids.includes(i)), ratio: have.length / r.ing.length};
  }).filter(x => x.have.length > 0)
    .sort((a, b) => b.ratio - a.ratio || a.miss.length - b.miss.length || b.have.length - a.have.length).slice(0, 4);

  const names = listNames(ids, L);
  if (!scored.length) {
    return R(L, `I don't have a built-in recipe for ${names} yet. Open **Discover Recipes** and press **Search Online Recipes** to search TheMealDB. You can also add more ingredients and ask me again.`,
                `${names} తో నా దగ్గర ఇంకా రెసిపీ లేదు. **Discover Recipes** తెరిచి **Search Online Recipes** నొక్కి TheMealDB లో వెతకండి. మరికొన్ని పదార్థాలు జోడించి నన్ను మళ్ళీ అడగవచ్చు.`);
  }
  state.options = scored.map(x => x.r.id);
  const lines = scored.map((x, k) => {
    const nm = x.r.name[L];
    if (L === 'te') return `${k + 1}. **${nm}** - ${x.miss.length ? 'లేనివి: ' + listNames(x.miss, L) : 'అన్ని పదార్థాలు ఉన్నాయి'}`;
    return `${k + 1}. **${nm}** - ${x.miss.length ? 'you still need: ' + listNames(x.miss, L) : 'you have everything'}`;
  });
  let html = pick(L, `${fromPantry ? 'With your pantry (' + names + ')' : 'With ' + names} I can guide you through these:\n`,
                      `${fromPantry ? 'మీ ప్యాంట్రీ (' + names + ')' : names} తో ఈ వంటకాలు వండడంలో నేను సహాయం చేస్తాను:\n`) + lines.join('\n');
  html += pick(L, '\n\nTap a dish, or say its number, and I will explain it step by step.', '\n\nఒక వంటకాన్ని నొక్కండి, లేదా దాని నంబర్ చెప్పండి, నేను స్టెప్ బై స్టెప్ వివరిస్తాను.');
  const spoken = pick(L, `With ${names}, I can guide you through ${scored.length} dishes: ` + scored.map(x => x.r.name.en).join(', ') + '. Say a number or tap a dish and I will explain it step by step.',
                          `${names} తో ${scored.length} వంటకాలు చెప్పగలను: ` + scored.map(x => x.r.name.te).join(', ') + '. ఒక నంబర్ చెప్పండి లేదా వంటకాన్ని నొక్కండి, నేను స్టెప్ బై స్టెప్ వివరిస్తాను.');
  const out = {html, speak: [{t: spoken, l: L}], options: scored.map(x => ({label: '▶ ' + x.r.name[L], cmd: '@start:' + x.r.id})), emotion: 'happy', lang: L};
  if (ctx && ctx.results && ctx.results.length) {
    const top = ctx.results.slice(0, 3).map(r => `${esc(r.name)} (${r.matched}/${r.total})`).join(', ');
    out.html += pick(L, `\n\nYour latest online search also found ${ctx.results.length} recipes. Top matches: ${top}. Open one and say "read this recipe".`,
                         `\n\nమీ తాజా ఆన్‌లైన్ శోధనలో ${ctx.results.length} వంటకాలు దొరికాయి. ఉత్తమ సరిపోలికలు: ${top}. ఒకటి తెరిచి "ఈ రెసిపీ చదువు" అనండి.`);
  }
  return out;
}

/* ---------- command parsing while cooking ---------- */
function controlOf(t) {
  if (/^(next|continue|go on|go ahead|proceed|next step|then|and then|ready|done|ok|okay)[\s.!?]*$/.test(t) ||
      /^(ok|okay),? (next|go on|continue)/.test(t) ||
      ['తరువాత','తర్వాత','ముందుకు','కొనసాగించు','నెక్స్ట్','అయింది','అయ్యింది','సరే'].some(k => t === k || t.startsWith(k + ' ') || t.startsWith(k + '.'))) return 'next';
  if (/^(previous|prev|back|go back|last step|previous step)[\s.!?]*$/.test(t) || ['వెనక్కి','వెనుకకు','మునుపటి','ప్రీవియస్','ముందు స్టెప్'].some(k => t.includes(k))) return 'prev';
  if (/(repeat|say that again|once more|say again|again)/.test(t) || ['మళ్ళీ చెప్పు','మళ్లీ చెప్పు','రిపీట్','మరోసారి','మళ్ళీ చెప్పండి','మళ్లీ చెప్పండి'].some(k => t.includes(k))) return 'repeat';
  if (/(start over|restart|from the beginning|from the start)/.test(t) || ['మొదటి నుండి','మొదటినుంచి','మొదటి నుంచి','మళ్ళీ మొదలు'].some(k => t.includes(k))) return 'restart';
  if (/^(stop|cancel|quit|exit|end|enough|pause)[\s.!?]*$/.test(t) || ['ఆపు','ఆపండి','స్టాప్','చాలు'].some(k => t === k || t.startsWith(k + ' '))) return 'stop';
  if (/(all steps|full recipe|whole recipe|read all|read everything|all the steps)/.test(t) || ['అన్ని స్టెప్స్','మొత్తం రెసిపీ','పూర్తి రెసిపీ','అన్ని స్టెప్'].some(k => t.includes(k))) return 'all';
  const m = t.match(/(?:step|స్టెప్)\s*(?:number\s*)?(\d+)/);
  if (m) return 'goto:' + m[1];
  return null;
}

/* ---------- the main entry point ---------- */
function newState(lang) { return {lang: lang || 'en', cook: null, options: null}; }

function answer(raw, ctx, state) {
  ctx = ctx || {};
  const original = String(raw || '').trim();
  const t = clean(original);
  const L = hasTe(original) ? 'te' : ((state.lang === 'te' && (/^@/.test(original) || !/[a-z]/.test(t))) ? 'te' : 'en');
  const Lc = state.cook ? (hasTe(original) ? 'te' : (/^@/.test(original) ? state.cook.lang : state.cook.lang)) : L;

  /* A. button commands */
  if (original.startsWith('@')) {
    const cmd = original.slice(1);
    if (cmd.startsWith('start:')) { const r = recipeById(cmd.slice(6)); if (r) return startRecipe(state, r, state.lang, ctx); }
    if (cmd === 'readpage') return readPage(state, ctx, state.lang);
    return cookCommand(state, cmd, Lc);
  }
  if (!t) return R(L, 'I am listening. What would you like to know?', 'నేను వింటున్నాను. ఏమి తెలుసుకోవాలనుకుంటున్నారు?');

  /* B. cooking controls (only while a recipe is active) */
  if (state.cook) {
    const c = controlOf(t);
    if (c) return cookCommand(state, c, hasTe(original) ? 'te' : state.cook.lang);
  } else {
    const c = controlOf(t);
    if (c === 'stop') return R(L, 'Okay, stopped.', 'సరే, ఆపేశాను.', {stopSpeech: true});
  }

  /* C. picking a suggested dish by number */
  if (state.options && state.options.length) {
    const num = t.match(/^(?:no\.?|number|option|#|dish)?\s*([1-4])[\s.!?]*$/);
    const ord = {first:1, second:2, third:3, fourth:4, one:1, two:2, three:3, four:4, 'మొదటి':1, 'రెండవ':2, 'రెండో':2, 'రెండు':2, 'మూడవ':3, 'మూడో':3, 'మూడు':3, 'నాలుగవ':4, 'నాలుగు':4, 'ఒకటి':1};
    let k = num ? parseInt(num[1], 10) : 0;
    if (!k) Object.keys(ord).forEach(w => { if (!k && new RegExp(/^[a-z]+$/.test(w) ? '(^|[^a-z])' + w + '($|[^a-z])' : w).test(t) && t.length < 25) k = ord[w]; });
    if (k && state.options[k - 1]) return startRecipe(state, recipeById(state.options[k - 1]), L, ctx);
  }

  /* D. language switch */
  if (/(speak|talk|reply|answer|say).{0,12}telugu|in telugu|telugu lo|telugulo/.test(t) || ['తెలుగులో','తెలుగు లో','తెలుగు మాట్లాడు'].some(k => t.includes(k))) {
    state.lang = 'te'; if (state.cook) { state.cook.lang = 'te'; }
    return R('te', 'x', 'సరే! ఇప్పటి నుండి తెలుగులో మాట్లాడతాను. మీరు ఇంగ్లీష్‌లో అడిగితే ఇంగ్లీష్‌లో సమాధానం ఇస్తాను.', {emotion: 'happy', setLang: 'te'});
  }
  if (/(speak|talk|reply|answer|say).{0,12}english|in english/.test(t) || ['ఇంగ్లీష్‌లో','ఇంగ్లీష్ లో','ఇంగ్లీషులో','ఇంగ్లిష్'].some(k => t.includes(k.replace(/\u200c/g, '')))) {
    state.lang = 'en'; if (state.cook) { state.cook.lang = 'en'; }
    return R('en', 'Sure! I will speak English now. If you ask in Telugu, I will answer in Telugu.', 'x', {emotion: 'happy', setLang: 'en'});
  }

  /* E. small talk */
  if (t.length < 32 && (/^(hi+|hello+|hey+|hii+|namaste|namaskar\w*|yo|good (morning|afternoon|evening))\b/.test(t) || ['నమస్కారం','నమస్తే','హలో','హాయ్','శుభోదయం','శుభ సాయంత్రం'].some(k => t.includes(k)))) {
    const nm = ctx.displayName ? (pick(L, ' ' + ctx.displayName, ' ' + ctx.displayName)) : '';
    return R(L, `Hello${nm}! I am Chitti, your robot chef. Ask me about any part of the website, or tell me your ingredients and I will guide you through cooking.`,
                `నమస్కారం${nm}! నేను చిట్టిని, మీ రోబో చెఫ్‌ని. వెబ్‌సైట్‌లోని ఏ భాగం గురించైనా అడగండి, లేదా మీ పదార్థాలు చెప్పండి, వంట చేయడంలో నేను మార్గదర్శనం చేస్తాను.`, {emotion: 'happy', wave: true});
  }
  if (t.length < 40 && (/(thank|thanks|thx|awesome|great job|nice|cool)/.test(t) || ['ధన్యవాదాలు','థాంక్స్','థాంక్యూ','బాగుంది','సూపర్'].some(k => t.includes(k)))) {
    return R(L, 'You are welcome! Happy cooking!', 'మీకు స్వాగతం! హ్యాపీ కుకింగ్!', {emotion: 'happy', wave: true});
  }
  if (t.length < 25 && (/(^|[^a-z])(bye|goodbye|see you|good night)/.test(t) || ['బై','వీడ్కోలు','సెలవు'].some(k => t.includes(k)))) {
    return R(L, 'Goodbye! Come back whenever you are hungry!', 'సెలవు! ఆకలేసినప్పుడు మళ్ళీ రండి!', {emotion: 'happy', wave: true});
  }
  if (/how are you|how r u|how do you do/.test(t) || ['ఎలా ఉన్నావు','ఎలా ఉన్నారు','బాగున్నావా'].some(k => t.includes(k))) {
    return R(L, 'I am doing great and ready to cook! What can I help you with?', 'నేను చాలా బాగున్నాను, వండడానికి సిద్ధంగా ఉన్నాను! మీకు ఏం సహాయం చేయాలి?', {emotion: 'happy'});
  }
  if (/(who are you|your name|what are you|who is chitti|what is chitti|about you|introduce yourself)/.test(t) || ['నువ్వు ఎవరు','నీ పేరు','మీరు ఎవరు','మీ పేరు','చిట్టి ఎవరు','నీ గురించి'].some(k => t.includes(k))) return Rs(L, 'who', {emotion: 'happy', wave: true});

  /* F. substitutes */
  const subWords = /(substitut|instead of|replace|replacement|alternative|alternate|don'?t have|do not have|dont have|out of|run out|ran out|without|no (butter|milk|egg|garlic|onion|tomato|cheese)|can'?t find|missing)/.test(t) ||
                   ['బదులు','ప్రత్యామ్నాయ','సబ్స్టిట్యూట్','లేకపోతే','లేదు','అయిపోయింది','లేకుండా'].some(k => t.includes(k));
  if (subWords && !/(login|password|account)/.test(t)) {
    const ids = findIng(t);
    if (ids.length) {
      const body = ids.map(i => `**${ingName(i, L)}**: ${pick(L, SUBS[i].en, SUBS[i].te)}`).join('\n');
      const head = pick(L, 'Here are substitutes you can try:\n', 'ప్రయత్నించదగిన ప్రత్యామ్నాయాలు:\n');
      return R(L, head + body, head + body, {emotion: 'happy'});
    }
    return R(L, 'Which ingredient are you missing? For example, say "substitute for butter" or "I don\'t have eggs". I know substitutes for butter, milk, eggs, garlic, onion, tomato, cheese, chicken, rice, pasta, oil, potato, bread, paneer, lemon and curd.',
                'ఏ పదార్థం లేదు? ఉదాహరణకు "వెన్నకు బదులు ఏమి?" లేదా "గుడ్లు లేవు" అనండి. వెన్న, పాలు, గుడ్లు, వెల్లుల్లి, ఉల్లిపాయ, టమాటా, జున్ను, చికెన్, అన్నం, పాస్తా, నూనె, బంగాళాదుంప, బ్రెడ్, పనీర్, నిమ్మ, పెరుగు వంటి వాటికి ప్రత్యామ్నాయాలు నాకు తెలుసు.');
  }

  /* G. read the recipe currently open on the website */
  if (/(read|explain|guide|walk|tell).{0,25}(this|current|open|selected).{0,12}(recipe|dish|page)|(this|current) recipe|cook this/.test(t) ||
      ['ఈ రెసిపీ','ఈ వంటకం','ఈ వంట'].some(k => t.includes(k))) return readPage(state, ctx, L);

  /* H. a named dish ("how to make fried rice") */
  for (const r of RECIPES) {
    if (r.kw.some(k => t.includes(k)) || r.tkw.some(k => t.includes(k))) return startRecipe(state, r, L, ctx);
  }

  /* I. website sections (most specific first) */
  if (/(log ?in|sign ?in|sign ?up|register|account|password|username|log ?out|sign ?out|demo)/.test(t) || ['లాగిన్','ఖాతా','పాస్‌వర్డ్','పాస్వర్డ్','యూజర్','సైన్','నమోదు'].some(k => t.includes(k))) return Rs(L, 'login');
  if (/(meal ?plan|weekly|week plan|schedule|plan my)/.test(t) || ['వారపు','వారం','భోజన ప్రణాళిక','మీల్ ప్లాన్'].some(k => t.includes(k))) return Rs(L, 'mealplan');
  if (/(favou?rite|saved recipes|bookmark)/.test(t) || ['ఫేవరెట్','ఇష్టమైన','సేవ్'].some(k => t.includes(k))) return Rs(L, 'favourites');
  if (/(recipe page|shopping list|youtube|video|instructions page|download)/.test(t) || ['రెసిపీ పేజీ','షాపింగ్','వీడియో','యూట్యూబ్','డౌన్‌లోడ్','డౌన్లోడ్'].some(k => t.includes(k))) return Rs(L, 'recipepage');
  if (/(beef|vegetarian|non[- ]?veg|veg only|diet|halal|jain)/.test(t) || ['బీఫ్','శాకాహార','మాంసాహార','వెజ్','నాన్ వెజ్'].some(k => t.includes(k))) return Rs(L, 'diet');
  if (/(gemini|api key|\bapi\b|ai substitute|offline|internet)/.test(t) || ['జెమిని','జెమినీ','ఏపీఐ','ఇంటర్నెట్','ఆఫ్‌లైన్','ఆఫ్లైన్'].some(k => t.includes(k))) return Rs(L, 'gemini');
  if (/(how.{0,20}(match|rank|work)|matching|ranking|main ingredient|accuracy|percent)/.test(t) || ['మ్యాచింగ్','ర్యాంక్','ఎలా పనిచేస్తుంది','సరిపోలిక','శాతం'].some(k => t.includes(k))) return Rs(L, 'matching');
  if (/(discover|search|find (a )?recipes?|look ?up|themealdb|sample pantry)/.test(t) || ['డిస్కవర్','వెతుక','వెతక','సెర్చ్','శోధ'].some(k => t.includes(k))) return Rs(L, 'discover');

  /* J. "what can I cook?" - the heart of the bot */
  const mentioned = findIng(t).filter(i => i !== 'salt');
  const cookWord = /(^|[^a-z])(cook|cooking|make|prepare|recipes?|dish|dishes|eat|menu|meal|meals|lunch|dinner|breakfast|hungry|suggest|ideas?)($|[^a-z])|what to/.test(t) ||
                   ['వండ','వంట','చేయగలను','చేయవచ్చు','వంటకం','వంటకాలు','రెసిపీ','తినడానికి','ఆకలి','సూచించు'].some(k => t.includes(k));
  const mentionsPantry = /(pantry|selected|my ingredients|what i have|i have|at home|available)/.test(t) || ['ప్యాంట్రీ','ఎంచుకున్న','నా దగ్గర','ఇంట్లో','ఉన్న పదార్థాలు'].some(k => t.includes(k));
  if (cookWord || (mentioned.length && /(with|using|have|got|from|తో|ఉన్నాయి|ఉంది)/.test(t))) {
    if (mentioned.length) return suggestFromIngredients(state, mentioned, ctx, L, false);
    const pantryIds = ((ctx.pantry) || []).map(idOf).filter(Boolean);
    const uniq = pantryIds.filter((v, i, a) => a.indexOf(v) === i);
    if (uniq.length) return suggestFromIngredients(state, uniq, ctx, L, true);
    if (mentionsPantry || cookWord) {
      return R(L, 'Your pantry is empty right now. Add some ingredients in the left sidebar, for example Eggs, Rice and Onion, then ask me "what can I cook?" again. Or just tell me your ingredients, like "I have potato and onion".',
                  'మీ ప్యాంట్రీ ప్రస్తుతం ఖాళీగా ఉంది. ఎడమ సైడ్‌బార్‌లో గుడ్లు, అన్నం, ఉల్లిపాయ వంటి పదార్థాలను జోడించి, మళ్ళీ "ఏమి వండగలను?" అని అడగండి. లేదా "నా దగ్గర బంగాళాదుంప, ఉల్లిపాయ ఉన్నాయి" అని నాకే చెప్పండి.');
    }
  }

  /* K. pantry how-to and status */
  if (/(pantry|ingredient|sidebar|quick staple|add |remove |delete |clear )/.test(t) || ['ప్యాంట్రీ','పదార్థ','జోడించ','చేర్చ','తీసివేయ','సైడ్‌బార్','సైడ్బార్'].some(k => t.includes(k))) {
    if (/(my pantry|what.{0,12}(in|is in) my|how many|list my|show my)/.test(t) || ['నా ప్యాంట్రీ','ఏమున్నాయి','ఎన్ని'].some(k => t.includes(k))) return pantryStatus(ctx, L);
    return Rs(L, 'pantry');
  }

  /* L. where am I / what is this page */
  if (/(this page|this tab|this screen|where am i|current page|what is here)/.test(t) || ['ఈ పేజీ','ఈ ట్యాబ్','ఇక్కడ ఏమిటి'].some(k => t.includes(k))) {
    const key = ctx.loggedIn === false ? 'login' : (VIEW_KEY[ctx.view] || 'about');
    const intro = pick(L, `You are on ${ctx.view ? 'the **' + esc(ctx.view) + '** page' : 'the login page'}.\n\n`, `మీరు ${ctx.view ? '**' + esc(ctx.view) + '** పేజీలో' : 'లాగిన్ పేజీలో'} ఉన్నారు.\n\n`);
    return R(L, intro + SITE[key].en, intro + SITE[key].te);
  }

  /* M. whole-site questions */
  if (/(feature|what can (you|i|this|it)|sections|tabs|menu|options|capabilit|what does (it|this)|help|how to use|how do i use|guide me|start)/.test(t) || ['ఫీచర్','ఏమి చేయ','విభాగాల','సౌకర్య','సహాయం','ఎలా వాడాలి','ఎలా ఉపయోగించాలి','మార్గదర్శ'].some(k => t.includes(k))) return Rs(L, 'features', {emotion: 'happy'});
  if (/(^|[^a-z])(website|web site|site|app|application|project|py-?072|about|overview|purpose|explain|describe)($|[^a-z])|what is this/.test(t) || ['వెబ్సైట్','సైట్','యాప్','ప్రాజెక్ట్','గురించి','వివరించు','ఏమిటి'].some(k => t.includes(k))) return Rs(L, 'about', {emotion: 'happy'});
  if (/(my pantry|how many|status|summary|my favourites|my plan)/.test(t)) return pantryStatus(ctx, L);

  /* N. bare ingredient names ("egg and rice") -> treat as "cook with these" */
  if (mentioned.length) return suggestFromIngredients(state, mentioned, ctx, L, false);

  /* O. fallback */
  return R(L, 'I am not sure I understood that, but I know this website inside out and I know how to cook with your ingredients. Try asking: "What can I cook?", "Explain the website", "How do I add ingredients?" or "Substitute for butter".',
              'నాకు అది సరిగ్గా అర్థం కాలేదు, కానీ ఈ వెబ్‌సైట్ గురించి, మీ పదార్థాలతో వండడం గురించి నాకు బాగా తెలుసు. ఇలా అడగండి: "ఏమి వండగలను?", "వెబ్‌సైట్ గురించి చెప్పు", "పదార్థాలు ఎలా జోడించాలి?", లేదా "వెన్నకు బదులు ఏమి?"', {fallback: true});
}

function readPage(state, ctx, L) {
  if (ctx.recipe && ctx.recipe.steps && ctx.recipe.steps.length) return startSiteRecipe(state, ctx, L);
  return R(L, 'No recipe is open yet. Open any recipe from **Discover Recipes**, **Favourites** or the **Weekly Meal Plan**, then say "read this recipe". Or tell me your ingredients and I will suggest dishes I can explain right now.',
              'ఇంకా ఏ రెసిపీ తెరవలేదు. **Discover Recipes**, **Favourites** లేదా **Weekly Meal Plan** నుండి ఏదైనా రెసిపీ తెరిచి, "ఈ రెసిపీ చదువు" అనండి. లేదా మీ పదార్థాలు చెప్పండి, నేను ఇప్పుడే వివరించగల వంటకాలు సూచిస్తాను.');
}

function pantryStatus(ctx, L) {
  const p = ctx.pantry || [];
  const fav = ctx.favourites || 0, plan = ctx.planned || 0;
  if (!p.length) return R(L, `Your pantry is empty. You have ${fav} favourite recipes and ${plan} meals planned this week. Add ingredients in the left sidebar to get started.`,
                              `మీ ప్యాంట్రీ ఖాళీగా ఉంది. మీకు ${fav} ఇష్టమైన వంటకాలు, ఈ వారం ${plan} భోజనాలు ప్రణాళికలో ఉన్నాయి. ప్రారంభించడానికి ఎడమ సైడ్‌బార్‌లో పదార్థాలు జోడించండి.`);
  const names = p.map(esc).join(', ');
  return R(L, `You have ${p.length} items in your pantry: ${names}. You also have ${fav} favourite recipes and ${plan} meals planned this week. Ask me "what can I cook?" to use them.`,
              `మీ ప్యాంట్రీలో ${p.length} పదార్థాలు ఉన్నాయి: ${names}. అలాగే ${fav} ఇష్టమైన వంటకాలు, ఈ వారం ${plan} భోజనాలు ప్రణాళికలో ఉన్నాయి. వాటితో వండడానికి "ఏమి వండగలను?" అని అడగండి.`);
}

function greeting(ctx, L) {
  const nm = ctx && ctx.displayName ? ' ' + ctx.displayName : '';
  const extra = (ctx && ctx.pantry && ctx.pantry.length) ? pick(L, ` I can see ${ctx.pantry.length} items in your pantry, so just ask "what can I cook?".`, ` మీ ప్యాంట్రీలో ${ctx.pantry.length} పదార్థాలు కనిపిస్తున్నాయి, కాబట్టి "ఏమి వండగలను?" అని అడగండి.`) : '';
  return R(L, `Hi${nm}! I am Chitti 2.0, your robot chef. I can explain every part of this website and guide you through cooking step by step, in English or Telugu.${extra}`,
              `నమస్కారం${nm}! నేను చిట్టి 2.0, మీ రోబో చెఫ్‌ని. ఈ వెబ్‌సైట్‌లోని ప్రతి భాగాన్ని వివరిస్తాను, ఇంగ్లీష్ లేదా తెలుగులో స్టెప్ బై స్టెప్ వంట నేర్పిస్తాను.${extra}`, {emotion: 'happy', wave: true});
}

function chips(ctx, L, state) {
  const c = [];
  if (ctx && ctx.recipe && ctx.recipe.steps && ctx.recipe.steps.length) c.push(pick(L, 'Read this recipe', 'ఈ రెసిపీ చదువు'));
  c.push(pick(L, 'What can I cook?', 'ఏమి వండగలను?'));
  c.push(pick(L, 'Explain the website', 'వెబ్‌సైట్ గురించి చెప్పు'));
  c.push(pick(L, 'How do I add ingredients?', 'పదార్థాలు ఎలా జోడించాలి?'));
  c.push(pick(L, 'Features', 'ఫీచర్లు ఏమిటి?'));
  c.push(pick(L, 'Substitute for butter', 'వెన్నకు బదులు ఏమి?'));
  return c;
}

return {answer, newState, greeting, chips, RECIPES, ING, findIng, controlOf, clean, hasTe, esc};
})();
"""

# --------------------------------------------------------------------------- #
# 2. THE BODY + UI  (Three.js 3D robot, chat panel, voice in/out)
# --------------------------------------------------------------------------- #
_STYLE = r"""
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:100%;height:100%;background:transparent;overflow:hidden;font-family:'Plus Jakarta Sans',-apple-system,'Segoe UI','Noto Sans Telugu','Nirmala UI',sans-serif;color:#1E2421}
button{font-family:inherit;cursor:pointer;border:0}
#launcher{position:absolute;right:0;bottom:0;width:84px;height:84px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#2D6A4F,#16302B);box-shadow:0 8px 24px rgba(22,48,43,.45),0 0 0 3px #E09F3E;display:none;align-items:center;justify-content:center;animation:bob 2.4s ease-in-out infinite}
#launcher .face{width:54px;height:38px;border-radius:14px;background:#0f1d1a;border:2px solid #8AB8A8;display:flex;align-items:center;justify-content:center;gap:9px;position:relative}
#launcher .eye{width:9px;height:13px;border-radius:5px;background:#8DFFE0;box-shadow:0 0 8px #8DFFE0;animation:blink 4s infinite}
#launcher .hat{position:absolute;top:-4px;left:50%;transform:translateX(-50%);width:30px;height:16px;background:#FAF6EF;border-radius:10px 10px 3px 3px}
#launcher .tag{position:absolute;top:-6px;right:-2px;background:#D95D39;color:#fff;font-size:10px;font-weight:700;padding:2px 6px;border-radius:10px}
@keyframes bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-5px)}}
@keyframes blink{0%,92%,100%{transform:scaleY(1)}95%{transform:scaleY(.1)}}
#panel{position:absolute;inset:0;display:flex;flex-direction:column;background:#FAF6EF;border-radius:22px;overflow:hidden;box-shadow:0 18px 50px rgba(22,48,43,.38),0 0 0 1px rgba(224,159,62,.55)}
#stage{position:relative;flex:0 0 238px;background:radial-gradient(circle at 50% 38%,#2f6a5c 0%,#1d4038 48%,#102420 100%);overflow:hidden}
#stage:before{content:"";position:absolute;inset:0;background:radial-gradient(circle,rgba(255,255,255,.14) 1px,transparent 1.5px) 0 0/26px 26px;opacity:.5}
#c{position:absolute;inset:0;width:100%;height:100%;display:block}
#fallback{position:absolute;inset:0;display:none;align-items:center;justify-content:center;font-size:92px}
#bar{position:absolute;top:8px;left:10px;right:10px;display:flex;align-items:center;justify-content:space-between;z-index:3}
#title{color:#FAF6EF;font-weight:700;font-size:14px;letter-spacing:.2px;text-shadow:0 1px 4px rgba(0,0,0,.4)}
#title small{display:block;font-weight:500;font-size:10px;opacity:.75;letter-spacing:.3px}
#ctrl{display:flex;gap:6px}
.pill{background:rgba(250,246,239,.16);color:#FAF6EF;border-radius:999px;font-size:12px;font-weight:700;padding:5px 10px;backdrop-filter:blur(4px);border:1px solid rgba(250,246,239,.28)}
.pill:hover{background:rgba(250,246,239,.3)}
.pill.on{background:#E09F3E;color:#16302B;border-color:#E09F3E}
#status{position:absolute;left:12px;bottom:8px;z-index:3;color:#cfeee3;font-size:11px;display:flex;align-items:center;gap:6px}
#dot{width:8px;height:8px;border-radius:50%;background:#8DFFE0;box-shadow:0 0 8px #8DFFE0}
#dot.talk{background:#E09F3E;box-shadow:0 0 10px #E09F3E;animation:pulse .6s infinite}
#dot.mic{background:#ff6b57;box-shadow:0 0 10px #ff6b57;animation:pulse .6s infinite}
@keyframes pulse{50%{transform:scale(1.5)}}
#log{flex:1;overflow-y:auto;padding:12px 12px 6px;display:flex;flex-direction:column;gap:9px;scroll-behavior:smooth}
.msg{max-width:92%;padding:9px 12px;border-radius:16px;font-size:13.5px;line-height:1.5;animation:pop .18s ease-out;word-wrap:break-word}
.msg.bot{background:#fff;border:1px solid #E5D9C8;border-top-left-radius:5px;align-self:flex-start;box-shadow:0 1px 3px rgba(0,0,0,.05)}
.msg.me{background:#D95D39;color:#fff;border-top-right-radius:5px;align-self:flex-end}
.msg.note{background:#FDE6DF;color:#8c2f19;font-size:12px;align-self:center;text-align:center;border-radius:12px}
.msg i{opacity:.7;font-size:12px}
.opts{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.opt{background:#DDF3E4;color:#1d5a3f;border-radius:999px;padding:6px 11px;font-size:12.5px;font-weight:700;border:1px solid #b9e3c8}
.opt:hover{background:#c6ecd3}
@keyframes pop{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
#chips{display:flex;gap:6px;overflow-x:auto;padding:4px 12px 8px;scrollbar-width:none}
#chips::-webkit-scrollbar{display:none}
.chip{flex:0 0 auto;background:#fff;border:1px solid #E5D9C8;color:#16302B;border-radius:999px;padding:6px 11px;font-size:12px;font-weight:600;white-space:nowrap}
.chip:hover{border-color:#D95D39;color:#B84726}
#steps{display:none;align-items:center;gap:6px;padding:6px 12px;background:#16302B;color:#FAF6EF;font-size:12px}
#steps b{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#steps button{background:#E09F3E;color:#16302B;border-radius:8px;padding:5px 9px;font-size:12px;font-weight:700}
#steps button.stop{background:#D95D39;color:#fff}
#form{display:flex;gap:6px;padding:8px 10px 10px;border-top:1px solid #E5D9C8;background:#F2EAE0}
#inp{flex:1;min-width:0;border:1px solid #E5D9C8;border-radius:999px;padding:9px 13px;font-size:13.5px;outline:none;background:#fff;font-family:inherit}
#inp:focus{border-color:#D95D39}
.round{width:38px;height:38px;border-radius:50%;background:#16302B;color:#fff;font-size:16px;flex:0 0 38px}
.round.send{background:#D95D39}
.round.rec{background:#c8321f;animation:pulse .8s infinite}
"""

_UI_JS = r"""
(function () {
  const $ = id => document.getElementById(id);
  const state = Brain.newState('en');
  let ctx = {};
  let muted = false, lang = 'en', open = true;
  let speaking = false, boundaryPulse = 0, emotion = 'normal', waveUntil = 0;
  let teNoteShown = false;

  /* ---------------- panel size / open-close (resizes the host iframe) ---------------- */
  function sizeHost() {
    const fe = window.frameElement; if (!fe) return;
    let vw = 1200, vh = 800;
    try { vw = window.parent.innerWidth; vh = window.parent.innerHeight; } catch (e) {}
    if (open) {
      const w = Math.min(392, vw - 16), h = Math.min(680, vh - 16);
      fe.style.width = w + 'px'; fe.style.height = h + 'px';
    } else { fe.style.width = '84px'; fe.style.height = '84px'; }
    $('panel').style.display = open ? 'flex' : 'none';
    $('launcher').style.display = open ? 'none' : 'flex';
    setTimeout(resize3D, 30);
  }
  function setOpen(v) { open = v; try { localStorage.setItem('chittiOpen', v ? '1' : '0'); } catch (e) {} sizeHost(); }
  try { if (localStorage.getItem('chittiOpen') === '0') open = false; } catch (e) {}
  $('min').onclick = () => setOpen(false);
  $('launcher').onclick = () => setOpen(true);
  try { window.parent.addEventListener('resize', sizeHost); } catch (e) {}

  /* ---------------- chat rendering ---------------- */
  function fmt(s) {
    return s.replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/(^|[\s(])_(.+?)_(?=[\s).,!?]|$)/g, '$1<i>$2</i>').replace(/\n/g, '<br>');
  }
  function addMsg(cls, html, options) {
    const d = document.createElement('div'); d.className = 'msg ' + cls; d.innerHTML = cls === 'me' ? Brain.esc(html) : fmt(html);
    if (options && options.length) {
      const o = document.createElement('div'); o.className = 'opts';
      options.forEach(op => { const b = document.createElement('button'); b.className = 'opt'; b.textContent = op.label; b.onclick = () => run(op.cmd, false); o.appendChild(b); });
      d.appendChild(o);
    }
    $('log').appendChild(d); $('log').scrollTop = $('log').scrollHeight;
  }

  function refreshChips() {
    const box = $('chips'); box.innerHTML = '';
    Brain.chips(ctx, lang, state).forEach(txt => { const b = document.createElement('button'); b.className = 'chip'; b.textContent = txt; b.onclick = () => run(txt, true); box.appendChild(b); });
    $('inp').placeholder = lang === 'te' ? 'చిట్టిని అడగండి… (తెలుగు లేదా English)' : 'Ask Chitti… (English or తెలుగు)';
    $('en').classList.toggle('on', lang === 'en'); $('te').classList.toggle('on', lang === 'te');
    $('mic').title = lang === 'te' ? 'తెలుగులో మాట్లాడండి' : 'Speak in English';
  }
  function refreshSteps() {
    const bar = $('steps');
    if (!state.cook) { bar.style.display = 'none'; return; }
    const c = state.cook, n = c.kind === 'builtin' ? c.recipe.steps.en.length : c.recipe.steps.length;
    const nm = c.kind === 'builtin' ? c.recipe.name[c.lang] : c.recipe.name;
    $('stepLabel').textContent = '🍳 ' + nm + ' · ' + (c.idx + 1) + '/' + n;
    bar.style.display = 'flex';
  }

  /* ---------------- speech output (browser built-in, instant, no API) ---------------- */
  const synth = window.speechSynthesis;
  let voices = [];
  function loadVoices() { try { voices = synth.getVoices() || []; } catch (e) { voices = []; } }
  if (synth) { loadVoices(); synth.onvoiceschanged = loadVoices; }
  function voiceFor(l) {
    const prefs = l === 'te' ? ['te-in', 'te'] : ['en-in', 'en-gb', 'en-us', 'en'];
    for (const p of prefs) { const v = voices.find(v => v.lang.replace('_', '-').toLowerCase().startsWith(p)); if (v) return v; }
    return null;
  }
  function cleanSpeech(s) {
    return s.replace(/\*\*/g, '').replace(/(^|\s)_|_(\s|$)/g, ' ').replace(/<[^>]+>/g, ' ')
      .replace(/[\u{1F000}-\u{1FFFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}✓✗•→▶🍳]/gu, ' ').replace(/\s+/g, ' ').trim();
  }
  function chunks(text) {
    const out = []; const parts = text.split(/(?<=[.!?।])\s+|\n+/);
    parts.forEach(p => { p = p.trim(); while (p.length > 170) { let cut = p.lastIndexOf(',', 170); if (cut < 40) cut = p.lastIndexOf(' ', 170); if (cut < 40) cut = 170; out.push(p.slice(0, cut)); p = p.slice(cut).trim(); } if (p) out.push(p); });
    return out;
  }
  let queue = [], qi = 0, runId = 0;
  function stopSpeech() { runId++; queue = []; speaking = false; try { synth && synth.cancel(); } catch (e) {} setDot(); }
  function speak(segs) {
    stopSpeech();
    if (muted || !synth || !segs) return;
    queue = [];
    segs.forEach(s => chunks(cleanSpeech(s.t)).forEach(c => queue.push({t: c, l: s.l})));
    if (!queue.length) return;
    if (segs.some(s => s.l === 'te') && !voiceFor('te') && !teNoteShown) {
      teNoteShown = true;
      addMsg('note', lang === 'te' ? '🔇 ఈ పరికరంలో తెలుగు వాయిస్ కనిపించలేదు, కాబట్టి తెలుగు టెక్స్ట్ మాత్రమే చూపిస్తాను. Microsoft Edge (Windows) లేదా Chrome (Android) లో తెలుగు వాయిస్ ఉంటుంది.' :
        '🔇 No Telugu voice was found on this device, so Telugu will show as text. Microsoft Edge (Windows) or Chrome on Android usually include a Telugu voice.');
    }
    const my = ++runId; qi = 0; speaking = true; setDot();
    setTimeout(() => { if (my === runId) next(my); }, 0);
  }
  function next(my) {
    if (my !== runId) return;
    if (qi >= queue.length) { speaking = false; setDot(); return; }
    const item = queue[qi++];
    const u = new SpeechSynthesisUtterance(item.t);
    const v = voiceFor(item.l); if (v) u.voice = v;
    u.lang = item.l === 'te' ? 'te-IN' : (v ? v.lang : 'en-IN');
    u.rate = item.l === 'te' ? 0.95 : 1.0; u.pitch = 1.08;
    u.onboundary = () => { boundaryPulse = 1; };
    u.onend = () => next(my); u.onerror = () => next(my);
    try { synth.speak(u); } catch (e) { speaking = false; setDot(); }
  }
  function setDot() { const d = $('dot'); d.className = listening ? 'mic' : (speaking ? 'talk' : ''); $('stxt').textContent = listening ? (lang === 'te' ? 'వింటున్నాను…' : 'Listening…') : (speaking ? (lang === 'te' ? 'మాట్లాడుతున్నాను…' : 'Speaking…') : (lang === 'te' ? 'సిద్ధం' : 'Ready')); }

  /* ---------------- speech input (browser built-in microphone) ---------------- */
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  let rec = null, listening = false;
  function toggleMic() {
    if (!SR) { addMsg('note', lang === 'te' ? 'ఈ బ్రౌజర్‌లో మైక్ ఇన్‌పుట్ లేదు. Chrome లేదా Edge వాడండి, లేదా టైప్ చేయండి.' : 'Voice input is not supported in this browser. Use Chrome or Edge, or type your question.'); return; }
    if (listening) { try { rec.stop(); } catch (e) {} return; }
    stopSpeech();
    rec = new SR(); rec.lang = lang === 'te' ? 'te-IN' : 'en-IN'; rec.interimResults = true; rec.continuous = false;
    let finalText = '';
    rec.onstart = () => { listening = true; $('mic').classList.add('rec'); setDot(); };
    rec.onresult = e => { let txt = ''; for (let i = e.resultIndex; i < e.results.length; i++) { txt += e.results[i][0].transcript; if (e.results[i].isFinal) finalText = txt; } $('inp').value = txt; };
    rec.onerror = e => { listening = false; $('mic').classList.remove('rec'); setDot(); if (e.error === 'not-allowed' || e.error === 'service-not-allowed') addMsg('note', lang === 'te' ? 'మైక్రోఫోన్ అనుమతి ఇవ్వండి (బ్రౌజర్ అడ్రస్ బార్‌లోని మైక్ చిహ్నం).' : 'Please allow microphone access (the mic icon in the browser address bar).'); };
    rec.onend = () => { listening = false; $('mic').classList.remove('rec'); setDot(); const v = (finalText || $('inp').value).trim(); if (v) { $('inp').value = ''; run(v, true); } };
    try { rec.start(); } catch (e) {}
  }
  $('mic').onclick = toggleMic;

  /* ---------------- the conversation loop ---------------- */
  function show(res, speakIt) {
    if (res.setLang) { lang = res.setLang; state.lang = lang; }
    if (res.stopSpeech) stopSpeech();
    addMsg('bot', res.html, res.options);
    emotion = res.emotion || 'normal';
    if (res.wave) waveUntil = performance.now() + 2200;
    refreshChips(); refreshSteps();
    if (speakIt !== false && !res.stopSpeech) speak(res.speak);
  }
  function run(text, asUser) {
    if (asUser) addMsg('me', text);
    show(Brain.answer(text, ctx, state), true);
  }
  $('form').onsubmit = e => { e.preventDefault(); const v = $('inp').value.trim(); if (!v) return; $('inp').value = ''; run(v, true); };
  $('en').onclick = () => setLang('en'); $('te').onclick = () => setLang('te');
  function setLang(l) {
    lang = l; state.lang = l;
    if (state.cook) { state.cook.lang = l; show(Brain.answer('@repeat', ctx, state), true); }
    refreshChips(); setDot();
  }
  $('mute').onclick = () => { muted = !muted; $('mute').textContent = muted ? '🔇' : '🔊'; if (muted) stopSpeech(); };
  $('sNext').onclick = () => run('@next', false); $('sPrev').onclick = () => run('@prev', false);
  $('sRep').onclick = () => run('@repeat', false); $('sStop').onclick = () => run('@stop', false);

  window.addEventListener('message', e => {
    if (!e.data || e.data.type !== 'chitti-ctx') return;
    const first = !ctx || ctx.__none;
    const before = JSON.stringify([ctx.recipe && ctx.recipe.name, (ctx.pantry || []).length]);
    ctx = e.data.ctx || {};
    if (JSON.stringify([ctx.recipe && ctx.recipe.name, (ctx.pantry || []).length]) !== before) refreshChips();
  });

  /* ---------------- 3D robot ---------------- */
  let renderer, scene, camera, robot, head, armR, armL, heart, antennaBulb, mouthCanvas, faceCtx, faceTex, mouseX = 0, mouseY = 0, tHead = {x: 0, y: 0};
  let blinkT = 2.5, blinkV = 0;

  function rr(c, x, y, w, h, r) { c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath(); }
  function drawFace(mouth, open, em, t) {
    const c = faceCtx; c.clearRect(0, 0, 512, 320);
    const g = c.createLinearGradient(0, 0, 0, 320); g.addColorStop(0, '#0c1815'); g.addColorStop(1, '#16302B');
    rr(c, 8, 8, 496, 304, 78); c.fillStyle = g; c.fill(); c.lineWidth = 7; c.strokeStyle = 'rgba(141,255,224,.55)'; c.stroke();
    c.shadowColor = '#7CFFD4'; c.shadowBlur = 26; c.fillStyle = '#8DFFE0'; c.strokeStyle = '#8DFFE0'; c.lineCap = 'round';
    [166, 346].forEach(x => {
      if (em === 'happy') { c.lineWidth = 17; c.beginPath(); c.arc(x, 150, 38, Math.PI * 1.12, Math.PI * 1.88); c.stroke(); }
      else { const h = Math.max(6, 96 * open); rr(c, x - 36, 118 - h / 2 + 30, 72, h, 30); c.fill(); }
    });
    c.shadowBlur = 14;
    c.lineWidth = 13;
    if (mouth < 0.07) { c.beginPath(); c.arc(256, em === 'happy' ? 222 : 230, 46, Math.PI * 0.18, Math.PI * 0.82); c.stroke(); }
    else { c.beginPath(); c.ellipse(256, 244, 40 + mouth * 14, 8 + mouth * 40, 0, 0, Math.PI * 2); c.fillStyle = '#8DFFE0'; c.fill(); c.fillStyle = '#0c1815'; c.beginPath(); c.ellipse(256, 244 + mouth * 12, 26, 4 + mouth * 14, 0, 0, Math.PI * 2); c.fill(); }
    c.shadowBlur = 0; c.fillStyle = 'rgba(224,159,62,.55)';
    [[82, 214], [430, 214]].forEach(p => { c.beginPath(); c.ellipse(p[0], p[1], 20, 11, 0, 0, Math.PI * 2); c.fill(); });
    faceTex.needsUpdate = true;
  }
  function rshape(w, h, r) { const s = new THREE.Shape(), x = -w / 2, y = -h / 2; s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.quadraticCurveTo(x + w, y, x + w, y + r); s.lineTo(x + w, y + h - r); s.quadraticCurveTo(x + w, y + h, x + w - r, y + h); s.lineTo(x + r, y + h); s.quadraticCurveTo(x, y + h, x, y + h - r); s.lineTo(x, y + r); s.quadraticCurveTo(x, y, x + r, y); return s; }
  const M = (color, o) => new THREE.MeshStandardMaterial(Object.assign({color, roughness: .38, metalness: .12}, o || {}));

  function build3D() {
    const canvas = $('c');
    renderer = new THREE.WebGLRenderer({canvas, alpha: true, antialias: true});
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.outputEncoding = THREE.sRGBEncoding;
    scene = new THREE.Scene();
    camera = new THREE.PerspectiveCamera(35, 1.6, 0.1, 60); camera.position.set(0, 0.5, 9.4); camera.lookAt(0, 0.5, 0);
    scene.add(new THREE.AmbientLight(0xffffff, 0.72));
    const key = new THREE.DirectionalLight(0xffffff, 0.95); key.position.set(3, 5, 7); scene.add(key);
    const warm = new THREE.PointLight(0xffc47a, 0.7, 30); warm.position.set(-5, 2, 5); scene.add(warm);
    const rim = new THREE.PointLight(0x8AB8A8, 0.8, 30); rim.position.set(0, 4, -5); scene.add(rim);

    robot = new THREE.Group(); scene.add(robot);
    const cream = M(0xFFF7EA, {roughness: .3}), terra = M(0xD95D39), gold = M(0xE09F3E, {metalness: .4, roughness: .3}), sage = M(0x2D6A4F), dark = M(0x1d2a27, {metalness: .5});

    /* body (egg shaped) + chest ring + glowing heart */
    const body = new THREE.Mesh(new THREE.SphereGeometry(1, 40, 28), cream); body.scale.set(0.98, 1.08, 0.82); body.position.y = -0.95; robot.add(body);
    const band = new THREE.Mesh(new THREE.TorusGeometry(0.84, 0.07, 14, 60), terra); band.rotation.x = Math.PI / 2; band.position.y = -1.55; band.scale.set(1, 0.85, 1); robot.add(band);
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.36, 0.07, 16, 40), gold); ring.position.set(0, -0.82, 0.77); robot.add(ring);
    heart = new THREE.Mesh(new THREE.CircleGeometry(0.3, 32), new THREE.MeshBasicMaterial({color: 0xffd27a})); heart.position.set(0, -0.82, 0.775); robot.add(heart);
    const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.32, 0.3, 20), dark); neck.position.y = 0.12; robot.add(neck);
    const collar = new THREE.Mesh(new THREE.TorusGeometry(0.36, 0.06, 12, 36), terra); collar.rotation.x = Math.PI / 2; collar.position.y = 0.04; robot.add(collar);

    /* head: rounded box, glossy */
    head = new THREE.Group(); head.position.y = 1.2; robot.add(head);
    const hg = new THREE.ExtrudeGeometry(rshape(2.1, 1.6, 0.45), {depth: 1.1, bevelEnabled: true, bevelThickness: 0.18, bevelSize: 0.18, bevelSegments: 6, curveSegments: 18});
    hg.center(); head.add(new THREE.Mesh(hg, cream));
    mouthCanvas = document.createElement('canvas'); mouthCanvas.width = 512; mouthCanvas.height = 320; faceCtx = mouthCanvas.getContext('2d');
    faceTex = new THREE.CanvasTexture(mouthCanvas); faceTex.encoding = THREE.sRGBEncoding; faceTex.anisotropy = 4;
    const visor = new THREE.Mesh(new THREE.PlaneGeometry(1.86, 1.16), new THREE.MeshBasicMaterial({map: faceTex, transparent: true})); visor.position.z = 0.745; head.add(visor);
    [-1, 1].forEach(s => { const ear = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.3, 0.26, 28), gold); ear.rotation.z = Math.PI / 2; ear.position.set(s * 1.36, 0, 0); head.add(ear);
      const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.17, 0.3, 20), terra); cap.rotation.z = Math.PI / 2; cap.position.set(s * 1.38, 0, 0); head.add(cap); });
    /* chef hat */
    const hband = new THREE.Mesh(new THREE.CylinderGeometry(0.78, 0.82, 0.3, 32), M(0xffffff)); hband.position.y = 0.98; head.add(hband);
    const puff = new THREE.Mesh(new THREE.SphereGeometry(0.9, 32, 20), M(0xffffff, {roughness: .6})); puff.scale.set(1, 0.72, 0.9); puff.position.y = 1.5; head.add(puff);
    [[-0.55, 1.45], [0.55, 1.45], [0, 1.72]].forEach(p => { const b = new THREE.Mesh(new THREE.SphereGeometry(0.4, 20, 14), M(0xffffff, {roughness: .6})); b.position.set(p[0], p[1], 0.05); head.add(b); });
    /* antenna light on the left ear */
    antennaBulb = new THREE.Mesh(new THREE.SphereGeometry(0.1, 16, 12), new THREE.MeshBasicMaterial({color: 0xff7a59})); antennaBulb.position.set(-1.38, 0.52, 0); head.add(antennaBulb);
    const stick = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.3, 8), dark); stick.position.set(-1.38, 0.35, 0); head.add(stick);

    /* arms (shoulder pivots) */
    function makeArm(side) {
      const g = new THREE.Group(); g.position.set(side * 1.08, -0.38, 0.05);
      g.add(new THREE.Mesh(new THREE.SphereGeometry(0.25, 20, 16), terra));
      const upper = new THREE.Mesh(new THREE.CylinderGeometry(0.13, 0.15, 0.8, 16), cream); upper.position.y = -0.46; g.add(upper);
      const hand = new THREE.Mesh(new THREE.SphereGeometry(0.22, 20, 16), gold); hand.position.y = -0.95; g.add(hand);
      robot.add(g); return g;
    }
    armR = makeArm(1); armL = makeArm(-1);

    /* hover base + glow ring + soft shadow */
    const base = new THREE.Mesh(new THREE.CylinderGeometry(0.62, 0.38, 0.22, 32), dark); base.position.y = -2.1; robot.add(base);
    const glow = new THREE.Mesh(new THREE.TorusGeometry(0.66, 0.05, 12, 48), new THREE.MeshBasicMaterial({color: 0x8DFFE0})); glow.rotation.x = Math.PI / 2; glow.position.y = -2.0; robot.add(glow);
    const sc = document.createElement('canvas'); sc.width = sc.height = 128; const sx = sc.getContext('2d'); const sg = sx.createRadialGradient(64, 64, 4, 64, 64, 62); sg.addColorStop(0, 'rgba(0,0,0,.5)'); sg.addColorStop(1, 'rgba(0,0,0,0)'); sx.fillStyle = sg; sx.fillRect(0, 0, 128, 128);
    const shadow = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 2.6), new THREE.MeshBasicMaterial({map: new THREE.CanvasTexture(sc), transparent: true, depthWrite: false})); shadow.rotation.x = -Math.PI / 2; shadow.position.y = -2.65; scene.add(shadow);
    robot.userData.shadow = shadow;
    resize3D(); drawFace(0, 1, 'normal', 0);
    requestAnimationFrame(loop);
  }

  function resize3D() {
    if (!renderer) return;
    const st = $('stage'), w = st.clientWidth, h = st.clientHeight; if (!w || !h) return;
    renderer.setSize(w, h, false); camera.aspect = w / h;
    camera.position.z = w / h < 1.4 ? 9.4 * (1.45 / (w / h)) : 9.4; camera.updateProjectionMatrix();
  }
  window.addEventListener('resize', resize3D);

  /* the robot's eyes follow the mouse anywhere on the website */
  function track(ev, rect) {
    const r = rect || $('stage').getBoundingClientRect(); const cx = r.left + r.width / 2, cy = r.top + r.height * 0.4;
    mouseX = Math.max(-1, Math.min(1, (ev.clientX - cx) / 380)); mouseY = Math.max(-1, Math.min(1, (ev.clientY - cy) / 300));
  }
  window.addEventListener('pointermove', e => track(e));
  try { const fe = window.frameElement; window.parent.document.addEventListener('mousemove', e => { const fr = fe.getBoundingClientRect(); track({clientX: e.clientX - fr.left, clientY: e.clientY - fr.top}); }); } catch (e) {}

  let last = performance.now(), mouthV = 0, lastFace = 0;
  function loop(now) {
    requestAnimationFrame(loop);
    if (!open) return;
    const dt = Math.min(0.05, (now - last) / 1000); last = now; const t = now / 1000;
    boundaryPulse = Math.max(0, boundaryPulse - dt * 4);
    const talkAmp = speaking ? Math.max(boundaryPulse, 0.3 + 0.3 * Math.abs(Math.sin(t * 13))) : 0;
    mouthV += (talkAmp - mouthV) * Math.min(1, dt * 22);

    robot.position.y = Math.sin(t * 1.7) * 0.09; robot.rotation.y = Math.sin(t * 0.6) * 0.07 + mouseX * 0.25;
    robot.userData.shadow.scale.setScalar(1 - Math.sin(t * 1.7) * 0.06);
    tHead.y += (mouseX * 0.55 - tHead.y) * Math.min(1, dt * 6); tHead.x += (mouseY * 0.28 - tHead.x) * Math.min(1, dt * 6);
    head.rotation.y = tHead.y; head.rotation.x = tHead.x + (speaking ? Math.sin(t * 7) * 0.035 : 0); head.rotation.z = Math.sin(t * 1.1) * 0.025;

    const waving = now < waveUntil;
    if (waving) { armR.rotation.z = 2.55 + Math.sin(t * 13) * 0.28; armR.rotation.x = 0; }
    else if (speaking) { armR.rotation.z = 0.75 + Math.sin(t * 3.1) * 0.4; armR.rotation.x = Math.sin(t * 2.2) * 0.35; }
    else { armR.rotation.z = 0.2 + Math.sin(t * 1.5) * 0.05; armR.rotation.x = 0; }
    armL.rotation.z = speaking ? -(0.55 + Math.sin(t * 2.6 + 1) * 0.3) : -(0.2 + Math.sin(t * 1.5 + 1) * 0.05);
    armL.rotation.x = speaking ? Math.sin(t * 2.0 + 2) * 0.3 : 0;

    heart.material.color.setHex(speaking ? 0xffe39a : 0xffbb55); heart.scale.setScalar(1 + Math.sin(t * (speaking ? 9 : 3)) * 0.12);
    antennaBulb.material.color.setHex(Math.sin(t * 4) > 0 ? 0xff7a59 : 0x7a2f1f);

    blinkT -= dt; if (blinkT <= 0) { blinkV = 1; blinkT = 2.5 + Math.random() * 3; }
    if (blinkV > 0) blinkV = Math.max(0, blinkV - dt * 7);
    const openEye = 1 - Math.sin(blinkV * Math.PI);
    if (now - lastFace > 33) { drawFace(mouthV, openEye, (!speaking && emotion === 'happy') || waving ? 'happy' : 'normal', t); lastFace = now; }
    renderer.render(scene, camera);
  }

  /* ---------------- start ---------------- */
  function boot() {
    refreshChips(); setDot(); sizeHost();
    if (window.THREE) { try { build3D(); } catch (e) { $('fallback').style.display = 'flex'; } }
    else { $('fallback').style.display = 'flex'; }
    show(Brain.greeting(ctx, lang), true);
  }
  setTimeout(boot, 450);
})();
"""

_BODY_HTML = r"""
<div id="launcher" title="Chitti 2.0"><div class="face"><div class="hat"></div><div class="eye"></div><div class="eye"></div></div><span class="tag">Ask</span></div>
<div id="panel">
  <div id="stage">
    <canvas id="c"></canvas><div id="fallback">🤖</div>
    <div id="bar">
      <div id="title">Chitti 2.0<small>Robot chef · English + తెలుగు</small></div>
      <div id="ctrl"><button class="pill on" id="en">EN</button><button class="pill" id="te">తెలుగు</button><button class="pill" id="mute" title="Mute / unmute voice">🔊</button><button class="pill" id="min" title="Minimise">–</button></div>
    </div>
    <div id="status"><span id="dot"></span><span id="stxt">Ready</span></div>
  </div>
  <div id="log"></div>
  <div id="chips"></div>
  <div id="steps"><b id="stepLabel"></b><button id="sPrev" title="Previous step">⏮</button><button id="sRep" title="Repeat">🔁</button><button id="sNext" title="Next step">Next ▶</button><button id="sStop" class="stop" title="Stop">■</button></div>
  <form id="form" autocomplete="off"><button type="button" class="round" id="mic">🎤</button><input id="inp" type="text" /><button type="submit" class="round send">➤</button></form>
</div>
"""


def _bot_document() -> str:
    """Assemble the full HTML document that lives inside Chitti's own iframe."""
    return (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<style>" + _STYLE + "</style></head><body>"
        + _BODY_HTML
        + "<script src='https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js'></script>"
        + "<script>" + _BRAIN_JS + "\n" + _UI_JS + "</script></body></html>"
    )


_ATTACH_JS = """
<script>
(function () {
  var BOT = __BOT__;
  var CTX = __CTX__;
  try {
    var P = window.parent, doc = P.document, f = doc.getElementById('chitti-frame');
    if (!f) {
      f = doc.createElement('iframe');
      f.id = 'chitti-frame';
      f.setAttribute('allow', 'microphone; autoplay');
      f.setAttribute('title', 'Chitti 2.0 robot assistant');
      f.style.cssText = 'position:fixed;right:18px;bottom:18px;width:392px;height:680px;border:0;' +
                        'z-index:2147483000;background:transparent;color-scheme:normal;';
      f.srcdoc = BOT;
      doc.body.appendChild(f);
    }
    var send = function () { try { f.contentWindow.postMessage({type: 'chitti-ctx', ctx: CTX}, '*'); } catch (e) {} };
    send(); setTimeout(send, 400); setTimeout(send, 1200); setTimeout(send, 3000);
    f.addEventListener('load', function () { setTimeout(send, 600); });
  } catch (err) {
    document.body.innerHTML = '<div style="font:13px sans-serif;color:#B93822">Chitti could not attach to the page: ' + err + '</div>';
  }
})();
</script>
"""


def render_chitti(context: dict[str, Any]) -> None:
    """Attach Chitti (a floating 3D robot) to the page and send it the live site context.

    The robot lives in a persistent iframe appended to the page body, so it keeps its
    conversation and cooking progress across Streamlit reruns. Only the small
    ``context`` dict (pantry, current page, open recipe...) is refreshed each run.
    """
    bot = json.dumps(_bot_document()).replace("</", "<\\/")
    ctx = json.dumps(context, ensure_ascii=False).replace("</", "<\\/")
    html = _ATTACH_JS.replace("__BOT__", bot).replace("__CTX__", ctx)
    components.html(html, height=0)
