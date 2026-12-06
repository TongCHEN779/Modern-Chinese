(function(){var D=[["l","p001.html","编撰者说明"],["l","p002.html","江—放锅"],["l","p003.html","小哥—觉觉佬"],["l","p004.html","哩咯啷—男"],["l","p005.html","下—打起发"],["l","p006.html","马疤子—汉奸"],["l","p007.html","冤头—话份"],["l","p008.html","满天红—挂栏"],["l","p009.html","清明雨—呀哇嘴巴"],["l","p010.html","马同意—打玄讲"],["l","p011.html","现—放藤"],["l","p012.html","津巴佬—懒"],["l","p013.html","泡皮—亏元"],["l","p014.html","开眼—官路"],["l","p015.html","后记"],["l","p016.html","附录"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
