// SPDX-License-Identifier: GPL-3.0-or-later
// SSHDRecomp.exe : le seul programme que le joueur lance. Il construit le jeu a partir de la copie du joueur, puis le lance.
//
//   SSHDRecomp     choisit la copie si besoin, construit si besoin, joue
//   SSHDRecomp --prepare --game=<copie> --data=<dossier> [--accept-vs-license]    construit, sans fenetre (setup/prepare.py)
//   SSHDRecomp --play --game=<copie> --data=<dossier> joue, sans rien demander
//
// <copie> : dossier contenant exefs et romfs, ou fichier .nup. <dossier> : par defaut RECOMPLAUNCHER_DATA, sinon recompdata a cote du programme.
// Codes de sortie propres a ce programme : 20 = jeu pas encore construit, 21 = copie du jeu introuvable. Sinon, celui du jeu ou de setup.
#include <windows.h>
#include <shellapi.h>
#include <shobjidl.h>

#include <string>
#include <vector>

namespace {

constexpr int kNotBuilt = 20, kNoCopy = 21;
const wchar_t* const kTitle = L"SSHD Recomp";

const wchar_t* tr(const wchar_t* en, const wchar_t* fr) { return PRIMARYLANGID(GetUserDefaultUILanguage()) == LANG_FRENCH ? fr : en; }

std::wstring env_var(const wchar_t* name) {
    const DWORD n = GetEnvironmentVariableW(name, nullptr, 0);
    if (n == 0) return {};
    std::wstring s(n, L'\0');
    s.resize(GetEnvironmentVariableW(name, s.data(), n));
    return s;
}

std::wstring exe_dir() {
    std::wstring s(32768, L'\0');
    s.resize(GetModuleFileNameW(nullptr, s.data(), static_cast<DWORD>(s.size())));
    return s.substr(0, s.find_last_of(L"\\/"));
}

bool is_file(const std::wstring& p) {
    const DWORD a = GetFileAttributesW(p.c_str());
    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
}
bool is_dir(const std::wstring& p) {
    const DWORD a = GetFileAttributesW(p.c_str());
    return a != INVALID_FILE_ATTRIBUTES && (a & FILE_ATTRIBUTE_DIRECTORY);
}

std::string read_file(const std::wstring& p) {
    HANDLE h = CreateFileW(p.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, 0, nullptr);
    if (h == INVALID_HANDLE_VALUE) return {};
    std::string s(65536, '\0');
    DWORD n = 0;
    if (!ReadFile(h, s.data(), static_cast<DWORD>(s.size()), &n, nullptr)) n = 0;
    CloseHandle(h);
    s.resize(n);
    return s;
}

// Un argument entre guillemets, selon les regles de CommandLineToArgvW.
std::wstring quoted(const std::wstring& a) {
    std::wstring r = L"\"";
    size_t slashes = 0;
    for (const wchar_t c : a) {
        if (c == L'\\') { ++slashes; continue; }
        r.append(c == L'"' ? slashes * 2 + 1 : slashes, L'\\');
        slashes = 0;
        r += c;
    }
    r.append(slashes * 2, L'\\');
    return r + L"\"";
}

// Lance un programme et attend sa fin. pipes : il herite de la sortie de celui-ci (le lanceur la lit).
int run(const std::vector<std::wstring>& args, const std::wstring& cwd, DWORD flags, bool pipes) {
    std::wstring cmd;
    for (const std::wstring& a : args) cmd += (cmd.empty() ? L"" : L" ") + quoted(a);
    STARTUPINFOW si{};
    si.cb = sizeof si;
    if (pipes) {
        si.dwFlags = STARTF_USESTDHANDLES;
        si.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
        si.hStdOutput = GetStdHandle(STD_OUTPUT_HANDLE);
        si.hStdError = GetStdHandle(STD_ERROR_HANDLE);
        for (HANDLE h : {si.hStdInput, si.hStdOutput, si.hStdError})
            if (h && h != INVALID_HANDLE_VALUE) SetHandleInformation(h, HANDLE_FLAG_INHERIT, HANDLE_FLAG_INHERIT);
    }
    PROCESS_INFORMATION pi{};
    if (!CreateProcessW(args[0].c_str(), cmd.data(), nullptr, nullptr, pipes, flags, nullptr, cwd.c_str(), &si, &pi)) return -1;
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD code = 1;
    GetExitCodeProcess(pi.hProcess, &code);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return static_cast<int>(code);
}

int prepare(const std::wstring& root, const std::wstring& data, const std::wstring& game, bool license, bool console) {
    std::vector<std::wstring> a = {root + L"\\python\\python.exe", L"-u", root + L"\\setup\\prepare.py", L"--data=" + data};
    if (!game.empty()) a.push_back(L"--game=" + game);
    if (license) a.push_back(L"--accept-vs-license");
    return run(a, root, console ? CREATE_NEW_CONSOLE : CREATE_NO_WINDOW, !console);
}

int play(const std::wstring& data, const std::wstring& game) {
    const std::wstring dir = data + L"\\game", exe = dir + L"\\sshd.exe";
    if (!is_file(exe) || !is_file(dir + L"\\build.json")) return kNotBuilt;
    const std::wstring copy = is_dir(game) ? game : data + L"\\nup_dump";      // un .nup est deballe par setup/prepare.py
    if (!is_file(copy + L"\\exefs\\main") || !is_dir(copy + L"\\romfs")) return kNoCopy;
    CreateDirectoryW((data + L"\\logs").c_str(), nullptr);
    return run({exe, L"--exefs", copy + L"\\exefs", L"--romfs", copy + L"\\romfs", L"--ini", L"sshd.ini", L"--gfx", L"window", L"--log", L"..\\logs\\sshd.log"},
                dir, CREATE_NO_WINDOW, false);
}

std::wstring pick(bool folder) {
    std::wstring out;
    IFileOpenDialog* d = nullptr;
    if (FAILED(CoCreateInstance(CLSID_FileOpenDialog, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&d)))) return out;
    if (folder) {
        d->SetOptions(FOS_PICKFOLDERS | FOS_FORCEFILESYSTEM);
        d->SetTitle(tr(L"Choose the folder that contains exefs and romfs", L"Choisis le dossier qui contient exefs et romfs"));
    } else {
        const COMDLG_FILTERSPEC f = {L"NUP (*.nup)", L"*.nup"};
        d->SetFileTypes(1, &f);
        d->SetTitle(tr(L"Choose your .nup file", L"Choisis ton fichier .nup"));
    }
    IShellItem* item = nullptr;
    PWSTR path = nullptr;
    if (SUCCEEDED(d->Show(nullptr)) && SUCCEEDED(d->GetResult(&item))) {
        if (SUCCEEDED(item->GetDisplayName(SIGDN_FILESYSPATH, &path))) out = path;
        CoTaskMemFree(path);
        item->Release();
    }
    d->Release();
    return out;
}

std::string utf8(const std::wstring& w) {
    std::string s(static_cast<size_t>(WideCharToMultiByte(CP_UTF8, 0, w.data(), static_cast<int>(w.size()), nullptr, 0, nullptr, nullptr)), '\0');
    WideCharToMultiByte(CP_UTF8, 0, w.data(), static_cast<int>(w.size()), s.data(), static_cast<int>(s.size()), nullptr, nullptr);
    return s;
}
std::wstring wide(const std::string& s) {
    std::wstring w(static_cast<size_t>(MultiByteToWideChar(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), nullptr, 0)), L'\0');
    MultiByteToWideChar(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), w.data(), static_cast<int>(w.size()));
    return w;
}

// Sans lanceur : les questions sont posees ici, une seule fois.
int alone(const std::wstring& root, const std::wstring& data, std::wstring game) {
    CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED | COINIT_DISABLE_OLE1DDE);
    CreateDirectoryW(data.c_str(), nullptr);
    const std::wstring saved = data + L"\\game-path.txt";
    if (game.empty()) game = wide(read_file(saved));
    if (!is_dir(game) && !is_file(game)) {
        const int r = MessageBoxW(nullptr,
            tr(L"SSHD Recomp needs your own copy of The Legend of Zelda: Skyward Sword HD, version 1.0.1. No game file is included.\n\n"
               L"Is your copy a folder that contains \"exefs\" and \"romfs\"?\n\nYes: choose the folder.\nNo: choose a .nup file.",
               L"SSHD Recomp a besoin de ta propre copie de The Legend of Zelda: Skyward Sword HD, version 1.0.1. Aucun fichier du jeu n'est fourni.\n\n"
               L"Ta copie est-elle un dossier qui contient \"exefs\" et \"romfs\" ?\n\nOui : choisir le dossier.\nNon : choisir un fichier .nup."),
            kTitle, MB_YESNOCANCEL | MB_ICONINFORMATION);
        if (r == IDCANCEL) return 0;
        game = pick(r == IDYES);
        if (game.empty()) return 0;
    }
    if (read_file(data + L"\\game\\build.json") != read_file(root + L"\\setup\\versions.json")) {
        const int r = MessageBoxW(nullptr,
            tr(L"The game will now be built on this PC, from your copy. It takes about 10 to 30 minutes and 8 GB of free space.\n\n"
               L"If Microsoft's C++ build tools are missing, they are downloaded from Microsoft. Do you accept their license?\n"
               L"https://visualstudio.microsoft.com/license-terms/\n\nNo: continue only with tools already installed.",
               L"Le jeu va \u00eatre construit sur ce PC, \u00e0 partir de ta copie. Il faut environ 10 \u00e0 30 minutes et 8 Go libres.\n\n"
               L"Si les outils C++ de Microsoft manquent, ils sont t\u00e9l\u00e9charg\u00e9s chez Microsoft. Acceptes-tu leur licence ?\n"
               L"https://visualstudio.microsoft.com/license-terms/\n\nNon : continuer seulement avec les outils d\u00e9j\u00e0 install\u00e9s."),
            kTitle, MB_YESNOCANCEL | MB_ICONQUESTION);
        if (r == IDCANCEL) return 0;
        if (prepare(root, data, game, r == IDYES, true) != 0) {
            const std::wstring m = std::wstring(tr(L"The game could not be built. The reason is at the end of this file:\n",
                                               L"Le jeu n'a pas pu \u00eatre construit. La raison est \u00e0 la fin de ce fichier :\n")) + data + L"\\logs\\setup.log";
            MessageBoxW(nullptr, m.c_str(), kTitle, MB_ICONERROR);
            return 1;
        }
    }
    HANDLE h = CreateFileW(saved.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, 0, nullptr);
    if (h != INVALID_HANDLE_VALUE) {
        const std::string s = utf8(game);
        DWORD n = 0;
        WriteFile(h, s.data(), static_cast<DWORD>(s.size()), &n, nullptr);
        CloseHandle(h);
    }
    const int code = play(data, game);
    if (code != 0) {
        const std::wstring m = std::wstring(tr(L"The game stopped with an error. Its log:\n", L"Le jeu s'est arr\u00eat\u00e9 sur une erreur. Son journal :\n")) + data + L"\\logs\\sshd.log";
        MessageBoxW(nullptr, m.c_str(), kTitle, MB_ICONERROR);
    }
    return code;
}

}  // namespace

int WINAPI wWinMain(HINSTANCE, HINSTANCE, PWSTR, int) {
    int argc = 0;
    wchar_t** argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    std::wstring game, data = env_var(L"RECOMPLAUNCHER_DATA"), mode;
    bool license = false;
    const auto value = [&](const std::wstring& a, const wchar_t* name, int& i, std::wstring& out) {
        const std::wstring n = name;
        if (a == n && i + 1 < argc) { out = argv[++i]; return true; }
        if (a.compare(0, n.size() + 1, n + L"=") == 0) { out = a.substr(n.size() + 1); return true; }
        return false;
    };
    for (int i = 1; i < argc; ++i) {
        const std::wstring a = argv[i];
        if (a == L"--prepare" || a == L"--play") mode = a;
        else if (a == L"--accept-vs-license") license = true;
        else if (!value(a, L"--game", i, game)) value(a, L"--data", i, data);
    }
    const std::wstring root = exe_dir();
    if (data.empty()) data = root + L"\\recompdata";
    if (mode == L"--prepare") return prepare(root, data, game, license, false);
    if (mode == L"--play") return play(data, game);
    return alone(root, data, game);
}
