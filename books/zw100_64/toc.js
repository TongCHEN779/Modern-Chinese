(function(){var D=[["l","p001.html","楔"],["g","第一部"],["l","p002.html","桃红给移民局的第一封信"],["l","p003.html","桑青日记——瞿塘峡"],["g","第二部"],["l","p004.html","桃红给移民局的第二封信"],["l","p005.html","桑青日记——北平"],["g","第三部"],["l","p006.html","桃红给移民局的第三封信"],["l","p007.html","桑青日记——台北"],["g","第四部"],["l","p008.html","桃红给移民局的第四封信"],["l","p009.html","桑青日记——美国独树镇"],["l","p010.html","跋 帝女雀填海"],["l","p011.html","后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
