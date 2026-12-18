' Lanza auto_bot.py oculto (sin ventana). Poner acceso directo a este archivo
' en shell:startup para que vigile el proceso del juego siempre.
' Ajustar la ruta si el repo esta en otra ubicacion.
Dim fso : Set fso = CreateObject("Scripting.FileSystemObject")
Dim here : here = fso.GetParentFolderName(WScript.ScriptFullName)
CreateObject("Wscript.Shell").Run "pythonw -u """ & here & "\auto_bot.py""", 0, False
