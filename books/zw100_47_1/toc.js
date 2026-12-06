(function(){var D=[["l","p001.html","总序"],["l","p002.html","卷首语"],["l","p003.html","一"],["l","p004.html","二"],["l","p005.html","三"],["l","p006.html","四"],["l","p007.html","五"],["l","p008.html","六"],["l","p009.html","七"],["l","p010.html","八"],["l","p011.html","九"],["l","p012.html","十"],["l","p013.html","十一"],["l","p014.html","十二"],["l","p015.html","十三"],["l","p016.html","十四"],["l","p017.html","十五"],["l","p018.html","十六"],["l","p019.html","十七"],["l","p020.html","十八"],["l","p021.html","十九"],["l","p022.html","二十"],["l","p023.html","二十一"],["l","p024.html","二十二"],["l","p025.html","二十三"],["l","p026.html","二十四"],["l","p027.html","二十五"],["l","p028.html","二十六"],["l","p029.html","二十七"],["l","p030.html","二十八"],["l","p031.html","尾声"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
