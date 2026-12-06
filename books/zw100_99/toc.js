(function(){var D=[["g","北极风情画"],["l","p001.html","一"],["l","p002.html","二"],["l","p003.html","三"],["l","p004.html","四"],["l","p005.html","五"],["l","p006.html","六"],["l","p007.html","七"],["l","p008.html","八"],["l","p009.html","九"],["l","p010.html","十"],["l","p011.html","一一"],["l","p012.html","一二"],["l","p013.html","一三"],["l","p014.html","一四"],["l","p015.html","一五"],["l","p016.html","一六"],["l","p017.html","一七"],["l","p018.html","一八"],["l","p019.html","一九"],["l","p020.html","二十"],["l","p021.html","二一"],["g","塔里的女人"],["l","p022.html","第一章"],["l","p023.html","第二章"],["l","p024.html","第三章"],["l","p025.html","第四章"],["l","p026.html","第五章"],["l","p027.html","第六章"],["l","p028.html","第七章"],["l","p029.html","尾"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
