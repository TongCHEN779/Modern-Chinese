(function(){var D=[["l","p01.html","普拉特尔的春天"],["l","p02.html","十字勋章"],["l","p03.html","贵妇失宠"],["l","p04.html","夏日小故事"],["l","p05.html","家庭女教师"],["l","p06.html","夜色朦胧"],["l","p07.html","火烧火燎的秘密"],["l","p08.html","日内瓦湖畔的一个插曲"],["l","p09.html","马来狂人"],["l","p10.html","一个陌生女人的来信"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
