(function(){var D=[["l","p001.html","黄金时代"],["l","p002.html","三十而立"],["l","p003.html","似水流年"],["g","革命时期的爱情"],["l","p004.html","序"],["l","p005.html","有关这篇小说"],["l","p006.html","第一章"],["l","p007.html","第二章"],["l","p008.html","第三章"],["l","p009.html","第四章"],["l","p010.html","第五章"],["l","p011.html","第六章"],["l","p012.html","第七章"],["l","p013.html","第八章"],["g","我的阴阳两界"],["l","p014.html","第一章"],["l","p015.html","第二章"],["l","p016.html","第三章"],["l","p017.html","第四章"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
