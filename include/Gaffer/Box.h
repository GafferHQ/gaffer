//////////////////////////////////////////////////////////////////////////
//
//  Copyright (c) 2013-2015, Image Engine Design Inc. All rights reserved.
//
//  Redistribution and use in source and binary forms, with or without
//  modification, are permitted provided that the following conditions are
//  met:
//
//      * Redistributions of source code must retain the above
//        copyright notice, this list of conditions and the following
//        disclaimer.
//
//      * Redistributions in binary form must reproduce the above
//        copyright notice, this list of conditions and the following
//        disclaimer in the documentation and/or other materials provided with
//        the distribution.
//
//      * Neither the name of John Haddon nor the names of
//        any other contributors to this software may be used to endorse or
//        promote products derived from this software without specific prior
//        written permission.
//
//  THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS
//  IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO,
//  THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR
//  PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR
//  CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL,
//  EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO,
//  PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR
//  PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF
//  LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING
//  NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
//  SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
//
//////////////////////////////////////////////////////////////////////////

#pragma once

#include "Gaffer/SubGraph.h"

#include <filesystem>

namespace Gaffer
{

IE_CORE_FORWARDDECLARE( Box )
IE_CORE_FORWARDDECLARE( Set )

/// Allows the user to encapsulate portions of a graph by adding nodes
/// as children and promoting a subset of plugs to the parent. Supports
/// optional referencing, whereby the node graph is loaded from an external
/// file.
class GAFFER_API Box : public SubGraph
{

	public :

		explicit Box( const std::string &name=defaultName<Box>() );
		~Box() override;

		GAFFER_NODE_DECLARE_TYPE( Gaffer::Box, BoxTypeId, SubGraph );

		/// Creation
		/// --------

		/// Creates a Box by containing a set of child nodes which
		/// were previously held by a different parent.
		/// \undoable
		static BoxPtr create( Node *parent, const Set *childNodes );

		using BoxSignal = Gaffer::Signals::Signal<void ( Box * )>;
		static BoxSignal &instanceCreatedSignal();

		/// Referencing
		/// -----------
		///
		/// By default, a Box's internal nodes are considered to be local,
		/// meaning that they are serialised into the same `.gfr` file as the
		/// Box itself. In this state, the child nodes are user-editable.
		/// Alternatively, Boxes may reference child nodes stored externally
		/// in a separate `.grf` file. This allows self-contained node graphs
		/// to be published and then referenced into multiple `.gfr` files. When
		/// referencing, the child nodes are not user-editable.

		/// Exports the internal node graph as a `.grf` file, ready for referencing.
		void exportReference( const std::filesystem::path &fileName ) const;
		/// Loads a previously exported `.grf` file, replacing the internal node graph.
		void loadReference( const std::filesystem::path &fileName );

		/// Returns true if this node is referencing a `.grf` file, and false if
		/// the child nodes are local.
		bool isReference() const;
		/// Returns the referenced file. If `isReference()` is false, returns an
		/// empty path.
		const std::filesystem::path &referenceFileName() const;

		/// Emitted when `referenceFileName()` changes, or when a reference
		/// is reloaded.
		BoxSignal &referenceChangedSignal();

		/// Returns true if `exportReference()` will include the `descendant` in
		/// the serialised `.grf` file, and false if it will instead be
		/// serialised with the main script.
		bool isReferenceable( const GraphComponent *descendant ) const;

		/// Reference Edits
		/// ===============
		///
		/// Although child nodes can not be edited when referenced, promoted
		/// plugs can be. This allows the user to control the internal network
		/// via an interface defined when the reference was published.
		///
		/// The Box node provides some - currently limited - tracking of
		/// such edits, exposing them via the following methods.

		bool hasMetadataEdit( const Plug *plug, const IECore::InternedString key ) const;
		/// Returns true if `plug` has been added as a child of a referenced plug.
		bool isChildEdit( const Plug *plug ) const;

		/// Legacy Methods
		/// ==============

		/// \deprecated Use `exportReference()` instead.
		void exportForReference( const std::filesystem::path &fileName ) const;

	protected :

		void constructionFinished() override;

		/// May be overridden to identify children that should not be included
		/// by `exportReference()`, and should not be removed by `loadReference()`.
		/// Typically these will be created in the constructor.
		virtual bool childIsReferenceable( const GraphComponent *child ) const;

	private :

		void loadReferenceInternal( const std::filesystem::path &fileName );

		BoxSignal m_referenceChangedSignal;

		class PlugEdits;
		struct ReferenceState;
		// Initialised lazily, when we first load a reference.
		std::unique_ptr<ReferenceState> m_referenceState;

		friend struct IECorePython::RefCountedAccessor;

};

/// \deprecated Use Box::Iterator etc instead.
using BoxIterator = FilteredChildIterator<TypePredicate<Box> >;
using RecursiveBoxIterator = FilteredRecursiveChildIterator<TypePredicate<Box> >;

} // namespace Gaffer
