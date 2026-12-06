(function(){var D=[["l","p001.html","地球"],["l","p002.html","I"],["l","p003.html","II"],["l","p004.html","III"],["l","p005.html","IV"],["l","p006.html","V"],["l","p007.html","VI"],["l","p008.html","VII"],["l","p009.html","VIII"],["l","p010.html","IX"],["l","p011.html","X"],["l","p012.html","XI"],["l","p013.html","XII"],["l","p014.html","XIII"],["l","p015.html","XIV"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
