(function(){var D=[["l","p001.html","八版赘言"],["l","p002.html","六版再致未央歌读者"],["l","p003.html","再版致未央歌读者"],["l","p004.html","前奏曲"],["l","p005.html","缘起"],["l","p006.html","献词"],["l","p007.html","楔子"],["l","p008.html","第一章"],["l","p009.html","第二章"],["l","p010.html","第三章"],["l","p011.html","第四章"],["l","p012.html","第五章"],["l","p013.html","第六章"],["l","p014.html","第七章"],["l","p015.html","第八章"],["l","p016.html","第九章"],["l","p017.html","第十章"],["l","p018.html","第十一章"],["l","p019.html","第十二章"],["l","p020.html","第十三章"],["l","p021.html","第十四章"],["l","p022.html","第十五章"],["l","p023.html","第十六章"],["l","p024.html","第十七章"],["l","p025.html","尾声"],["l","p026.html","谢辞"],["l","p027.html","出版后记"],["l","p028.html","附：散民舞曲简介"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
