import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/chat_api.dart';
import '../../api/support.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';
import '../../shared/glass.dart';
import '../../shared/help_sheet.dart';

/// S-04 Chat: the companion answers college questions from verified college
/// documents (with numbered sources) and offers everyday wellbeing support.
class ChatScreen extends ConsumerStatefulWidget {
  const ChatScreen({super.key});

  @override
  ConsumerState<ChatScreen> createState() => _ChatScreenState();
}

const suggestions = [
  'What are the library timings and fines?',
  'How much attendance do I need to write exams?',
  'How do I apply for revaluation?',
  "I'm feeling stressed about exams",
];

class _ChatScreenState extends ConsumerState<ChatScreen> {
  final _input = TextEditingController();
  final _scroll = ScrollController();
  final _messages = <ChatMessage>[];
  int? _conversationId;
  String _title = 'Companion';
  String? _streaming; // reply text arriving right now; '' = waiting
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _input.dispose();
    _scroll.dispose();
    super.dispose();
  }

  void _toBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scroll.hasClients) {
        _scroll.animateTo(
          _scroll.position.maxScrollExtent,
          duration: const Duration(milliseconds: 250),
          curve: Curves.easeOut,
        );
      }
    });
  }

  Future<void> _send(String raw) async {
    final text = raw.trim();
    if (text.isEmpty || _busy) return;
    final api = ref.read(chatApiProvider);
    setState(() {
      _busy = true;
      _error = null;
      _input.clear();
      _messages.add(ChatMessage(id: -1, role: 'user', content: text));
      _streaming = '';
    });
    _toBottom();
    Support? crisis;
    try {
      _conversationId ??= (await api.create()).id;
      await for (final event in api.send(_conversationId!, text)) {
        if (!mounted) return;
        switch (event) {
          case ChatMeta(:final userMessage, :final title):
            _messages[_messages.length - 1] = userMessage;
            _title = title;
          case ChatDelta(text: final delta):
            _streaming = (_streaming ?? '') + delta;
          case ChatDone(:final assistantMessage, :final support):
            _messages.add(assistantMessage);
            _streaming = null;
            if (support != null && support.isUrgent) crisis = support;
        }
        setState(() {});
        _toBottom();
      }
      ref.invalidate(conversationsProvider);
    } on AiConsentRequired {
      ref.invalidate(chatStatusProvider);
    } on ChatRateLimited catch (e) {
      _error = e.message;
    } on Exception {
      _error =
          'Could not send your message. Check your connection and try again.';
    } finally {
      if (mounted) {
        setState(() {
          _busy = false;
          _streaming = null;
          // Drop an optimistic message the server never confirmed.
          if (_messages.isNotEmpty && _messages.last.id == -1) {
            _input.text = _messages.removeLast().content;
          }
        });
      }
    }
    // Crisis card after the turn has fully finished (input ready again).
    if (crisis != null && mounted) await showSupportSheet(context, crisis);
  }

  Future<void> _open(Conversation c) async {
    final msgs = await ref.read(chatApiProvider).messages(c.id);
    if (!mounted) return;
    setState(() {
      _conversationId = c.id;
      _title = c.title;
      _messages
        ..clear()
        ..addAll(msgs);
      _error = null;
    });
    _toBottom();
  }

  void _newChat() => setState(() {
    _conversationId = null;
    _title = 'Companion';
    _messages.clear();
    _error = null;
  });

  Future<void> _showHistory() async {
    final picked = await showModalBottomSheet<Conversation>(
      context: context,
      isScrollControlled: true,
      builder: (_) => const SafeArea(child: GlassSheet(child: _HistoryList())),
    );
    if (picked != null) await _open(picked);
  }

  @override
  Widget build(BuildContext context) {
    final status = ref.watch(chatStatusProvider);
    return Scaffold(
      appBar: AppBar(
        title: Text(_title, overflow: TextOverflow.ellipsis),
        actions: [
          IconButton(
            key: const ValueKey('chat-history'),
            tooltip: 'Past chats',
            icon: const Icon(Icons.history),
            onPressed: _showHistory,
          ),
          IconButton(
            tooltip: 'New chat',
            icon: const Icon(Icons.add_comment_outlined),
            onPressed: _busy ? null : _newChat,
          ),
          IconButton(
            tooltip: 'Get help now',
            icon: const Icon(Icons.support_agent, color: AppTheme.sos),
            onPressed: () => showHelpSheet(context),
          ),
        ],
      ),
      body: Column(
        children: [
          const DisclaimerBar(),
          Expanded(
            child: status.when(
              loading: () => const Center(child: CircularProgressIndicator()),
              error: (_, _) => Center(
                child: TextButton(
                  onPressed: () => ref.invalidate(chatStatusProvider),
                  child: const Text('Could not load chat. Retry'),
                ),
              ),
              data: (s) => s.aiConsent ? _chat(s) : _ConsentCard(status: s),
            ),
          ),
        ],
      ),
    );
  }

  Widget _chat(ChatStatus s) {
    final text = Theme.of(context).textTheme;
    final showEmpty = _messages.isEmpty && _streaming == null;
    return Column(
      children: [
        if (!s.aiReplies)
          Padding(
            padding: const EdgeInsets.fromLTRB(12, 8, 12, 0),
            child: Text(
              'AI replies are not set up yet, so answers quote the college '
              'documents directly.',
              style: text.bodySmall,
              textAlign: TextAlign.center,
            ),
          ),
        Expanded(
          child: showEmpty
              ? _empty()
              : ListView(
                  controller: _scroll,
                  padding: const EdgeInsets.fromLTRB(12, 12, 12, 12),
                  children: [
                    for (final m in _messages) _Bubble(message: m),
                    if (_streaming != null)
                      _Bubble(
                        message: ChatMessage(
                          id: 0,
                          role: 'assistant',
                          content: _streaming!,
                        ),
                        typing: _streaming!.isEmpty,
                      ),
                  ],
                ),
        ),
        if (_error != null)
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            child: Text(
              _error!,
              style: TextStyle(color: Theme.of(context).colorScheme.error),
            ),
          ),
        _InputBar(
          controller: _input,
          busy: _busy,
          onSend: () => _send(_input.text),
        ),
      ],
    );
  }

  Widget _empty() {
    final text = Theme.of(context).textTheme;
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 24, 16, 16),
      children: [
        GlassPanel(
          lift: 1.3,
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'Hi! Ask me anything',
                style: text.headlineSmall?.copyWith(
                  fontWeight: FontWeight.w600,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                'College rules, attendance, exams, the library and hostel, or '
                "just how you're feeling. College answers come from verified "
                'college documents, with sources.',
                style: text.bodyMedium,
              ),
            ],
          ),
        ),
        const SizedBox(height: 16),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (var i = 0; i < suggestions.length; i++)
              ActionChip(
                key: ValueKey('suggestion-$i'),
                label: Text(suggestions[i]),
                onPressed: () => _send(suggestions[i]),
              ),
          ],
        ),
      ],
    );
  }
}

class _Bubble extends ConsumerWidget {
  const _Bubble({required this.message, this.typing = false});
  final ChatMessage message;
  final bool typing;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final scheme = Theme.of(context).colorScheme;
    final user = message.isUser;
    final radius = BorderRadius.only(
      topLeft: const Radius.circular(22),
      topRight: const Radius.circular(22),
      bottomLeft: Radius.circular(user ? 22 : 6),
      bottomRight: Radius.circular(user ? 6 : 22),
    );
    final bubble = Container(
      constraints: BoxConstraints(
        maxWidth: MediaQuery.sizeOf(context).width * 0.82,
      ),
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      decoration: BoxDecoration(
        borderRadius: radius,
        gradient: user
            ? LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [
                  scheme.primary,
                  Color.lerp(scheme.primary, Colors.black, 0.2)!,
                ],
              )
            : Glass.fill(context),
        border: user ? null : Border.all(color: Glass.rim(context)),
        boxShadow: Glass.depth(context, lift: 0.5),
      ),
      child: typing
          ? const _TypingDots()
          : Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                SelectableText(
                  message.content,
                  style: TextStyle(
                    color: user ? scheme.onPrimary : scheme.onSurface,
                    height: 1.4,
                  ),
                ),
                if (message.sources.isNotEmpty) ...[
                  const SizedBox(height: 10),
                  Wrap(
                    spacing: 6,
                    runSpacing: 6,
                    children: [
                      for (final s in message.sources)
                        ActionChip(
                          key: ValueKey('source-${s.number}'),
                          avatar: Text(
                            '${s.number}',
                            style: const TextStyle(fontWeight: FontWeight.w700),
                          ),
                          label: Text(s.title),
                          visualDensity: VisualDensity.compact,
                          onPressed: s.sourceUrl == null
                              ? null
                              : () => ref.read(linkOpenerProvider)(
                                  Uri.parse(s.sourceUrl!),
                                ),
                        ),
                    ],
                  ),
                ],
              ],
            ),
    );
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 5),
      child: Align(
        alignment: user ? Alignment.centerRight : Alignment.centerLeft,
        child: bubble,
      ),
    );
  }
}

class _TypingDots extends StatefulWidget {
  const _TypingDots();

  @override
  State<_TypingDots> createState() => _TypingDotsState();
}

class _TypingDotsState extends State<_TypingDots>
    with SingleTickerProviderStateMixin {
  late final _c = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 900),
  )..repeat();

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Semantics(
    label: 'Companion is typing',
    child: AnimatedBuilder(
      animation: _c,
      builder: (context, _) => Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          for (var i = 0; i < 3; i++)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 2),
              child: Opacity(
                opacity: 0.3 + 0.7 * ((_c.value * 3 - i).clamp(0.0, 1.0)),
                child: const CircleAvatar(radius: 4),
              ),
            ),
        ],
      ),
    ),
  );
}

class _InputBar extends StatelessWidget {
  const _InputBar({
    required this.controller,
    required this.busy,
    required this.onSend,
  });
  final TextEditingController controller;
  final bool busy;
  final VoidCallback onSend;

  @override
  Widget build(BuildContext context) => SafeArea(
    top: false,
    child: Padding(
      padding: const EdgeInsets.fromLTRB(10, 6, 10, 10),
      child: GlassPanel(
        radius: 28,
        blur: 20,
        lift: 1.2,
        padding: const EdgeInsets.fromLTRB(16, 4, 6, 4),
        child: Row(
          children: [
            Expanded(
              child: TextField(
                key: const ValueKey('chat-input'),
                controller: controller,
                minLines: 1,
                maxLines: 5,
                maxLength: 2000,
                textInputAction: TextInputAction.send,
                onSubmitted: (_) => onSend(),
                decoration: const InputDecoration(
                  hintText: 'Ask about college or how you feel…',
                  border: InputBorder.none,
                  enabledBorder: InputBorder.none,
                  focusedBorder: InputBorder.none,
                  filled: false,
                  counterText: '',
                ),
              ),
            ),
            IconButton.filled(
              key: const ValueKey('chat-send'),
              tooltip: 'Send',
              onPressed: busy ? null : onSend,
              icon: busy
                  ? const SizedBox.square(
                      dimension: 18,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.arrow_upward),
            ),
          ],
        ),
      ),
    ),
  );
}

/// Shown until the student turns on the ai_processing consent.
class _ConsentCard extends ConsumerStatefulWidget {
  const _ConsentCard({required this.status});
  final ChatStatus status;

  @override
  ConsumerState<_ConsentCard> createState() => _ConsentCardState();
}

class _ConsentCardState extends ConsumerState<_ConsentCard> {
  bool _busy = false;

  Future<void> _enable() async {
    setState(() => _busy = true);
    try {
      await ref.read(meApiProvider).giveConsents(widget.status.policyVersion, {
        'ai_processing': true,
      });
      ref
        ..invalidate(meProvider)
        ..invalidate(chatStatusProvider);
    } on Exception {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Could not save. Please try again.')),
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final ai = widget.status.aiReplies;
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        GlassPanel(
          lift: 1.3,
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('Turn on chat', style: text.headlineSmall),
              const SizedBox(height: 8),
              Text(
                ai
                    ? 'To write replies, your messages are sent to an AI '
                          'service (Anthropic). Emails, phone numbers and '
                          'register numbers are removed first. Your chats are '
                          'private: counsellors cannot read them.'
                    : 'Your messages are stored so you can see past chats. '
                          'Counsellors cannot read them.',
                style: text.bodyMedium,
              ),
              const SizedBox(height: 8),
              Text(
                'If a message suggests you may be in danger, the app shows '
                'helplines and alerts your college counsellor.',
                style: text.bodyMedium,
              ),
              const SizedBox(height: 16),
              FilledButton(
                key: const ValueKey('ai-consent-on'),
                onPressed: _busy ? null : _enable,
                child: const Text('Turn on chat'),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class _HistoryList extends ConsumerWidget {
  const _HistoryList();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final convs = ref.watch(conversationsProvider);
    return convs.when(
      loading: () => const Padding(
        padding: EdgeInsets.all(32),
        child: Center(child: CircularProgressIndicator()),
      ),
      error: (_, _) => const Padding(
        padding: EdgeInsets.all(24),
        child: Text('Could not load past chats.'),
      ),
      data: (list) => list.isEmpty
          ? const Padding(
              padding: EdgeInsets.all(24),
              child: Text('No past chats yet.'),
            )
          : ListView(
              shrinkWrap: true,
              padding: const EdgeInsets.fromLTRB(8, 0, 8, 12),
              children: [
                for (final c in list)
                  ListTile(
                    title: Text(
                      c.title,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                    subtitle: Text(
                      MaterialLocalizations.of(context)
                          .formatShortDate(c.lastMessageAt),
                    ),
                    onTap: () => Navigator.of(context).pop(c),
                    trailing: IconButton(
                      tooltip: 'Delete chat',
                      icon: const Icon(Icons.delete_outline),
                      onPressed: () async {
                        await ref.read(chatApiProvider).delete(c.id);
                        ref.invalidate(conversationsProvider);
                      },
                    ),
                  ),
              ],
            ),
    );
  }
}
