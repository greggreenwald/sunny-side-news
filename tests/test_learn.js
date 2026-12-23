// Run: node tests/test_learn.js
const a=require('assert'),L=require('../site/learn.js');
const mk=(t,topic='ai',pub='P'+t.length)=>({t,s:'',topic,pub});
const items=[...Array(40)].map((_,k)=>mk(`OpenAI story number${k} lab model`)).concat([...Array(40)].map((_,k)=>mk(`Whale story number${k} ocean`,'planet')));
const no=['Rocket launch delayed','Rocket launch hits orbit','Big rocket launch today'].map(t=>mk(t));
let m=L.study(no,[],items);
a(m.has('rocket')&&m.has('launch'));
a(L.move(mk('Another rocket launch'),m)<0);a.equal(L.move(mk('Whale calf born'),m),0);
let u=L.study([],no,items);a(L.move(mk('Another rocket launch'),u)>0&&L.move(mk('Another rocket launch'),u)<=1,'likes lift, but only so far');
a.equal(L.study([],no.map(i=>({...i,w:.4})),items).size,0,'three opens are not enough');
a(L.study([],[...no,...no].map(i=>({...i,w:.4})),items).has('rocket'),'six opens are');
a.equal(L.study(no.slice(0,1),[],items).size,0,'one story teaches nothing');
a.equal(L.study(items.slice(0,10),[],items).has('openai'),false,'a word common to the whole topic is not learned');
a.equal(L.study(no,no,items).size,0,'liked and disliked alike cancels out');
a.equal(L.study(no,[],items,['rocket']).has('rocket'),false,'a forgotten word stays forgotten');
a.equal(L.move(mk('Anything'),new Map()),0);
console.log('learning tests OK');
