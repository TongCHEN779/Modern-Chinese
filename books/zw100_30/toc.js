(function(){var D=[["l","p001.html","梦珂"],["l","p002.html","莎菲女士的日记"],["l","p003.html","韦护"],["l","p004.html","一九三〇年春上海（之一）"],["l","p005.html","从夜晚到天亮"],["l","p006.html","水"],["l","p007.html","一颗未出膛的枪弹"],["l","p008.html","我在霞村的时候"],["l","p009.html","夜"],["l","p010.html","在医院中"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
