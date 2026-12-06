(function(){var D=[["l","p001.html","道不尽的香港"],["l","p002.html","自序"],["l","p003.html","楔子"],["l","p004.html","第一章 你让我失身于你"],["l","p005.html","第二章 家乡里的外乡人"],["l","p006.html","第三章 遍山洋紫荆"],["l","p007.html","第四章 回首向来路"],["l","p008.html","第五章 雕花的太师椅"],["l","p009.html","第六章 十七行的算盘"],["l","p010.html","尾声"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
