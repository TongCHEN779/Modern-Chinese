(function(){var D=[["l","p001.html","简体版序 一本小说的因果"],["g","卷一 白衣"],["l","p002.html","万福巷里"],["l","p003.html","日头雨"],["l","p004.html","赤天谣"],["g","卷二 空门"],["l","p005.html","人世风情"],["l","p006.html","灯"],["l","p007.html","十一这个娘"],["g","卷三 天荒"],["l","p008.html","蛇仇"],["l","p009.html","好一片春雨"],["l","p010.html","荒城之夜"],["g","卷四 花雨"],["l","p011.html","大水"],["l","p012.html","思念"],["l","p013.html","满天花雨"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
