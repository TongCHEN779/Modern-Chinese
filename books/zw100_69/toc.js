(function(){var D=[["l","p001.html","我的邻居"],["l","p002.html","天二哥"],["l","p003.html","红灯"],["l","p004.html","弃婴"],["l","p005.html","新坟"],["l","p006.html","烛焰"],["l","p007.html","苦杯"],["l","p008.html","儿子"],["l","p009.html","拜堂"],["l","p010.html","吴老爹"],["l","p011.html","为彼祈求"],["l","p012.html","蚯蚓们"],["l","p013.html","负伤者"],["l","p014.html","白蔷薇——同学某君的自述"],["l","p015.html","后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
